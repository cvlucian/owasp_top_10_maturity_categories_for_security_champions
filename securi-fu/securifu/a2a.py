"""Teachers that other agents can find and talk to, with the A2A protocol 1.0.

There is one signed card for the house and one for each teacher. A message with text gets an answer
from the teacher. “Train me” begins a training, and every further message with the same context goes on with it until
the teacher says that it is done. A message with data ({"tool": "begin_play", "input": {…}}) uses the same tools as MCP.
"""

import json
import re
import secrets

from . import __version__
from .canon import digest, jcs, loads
from .company import small
from .house import Refused
from .tools import Tools

VERSION, KIND = "1.0", "application/a2a+json"
ERRORS = {"task": (-32001, "TASK_NOT_FOUND", "There is no such task. Every message is answered at once."), "push": (-32003, "PUSH_NOTIFICATION_NOT_SUPPORTED", "Push notifications are not supported."),
          "other": (-32004, "UNSUPPORTED_OPERATION", "This operation is not supported."), "card": (-32007, "EXTENDED_AGENT_CARD_NOT_CONFIGURED", "There is no extended card."),
          "version": (-32009, "VERSION_NOT_SUPPORTED", "This agent speaks A2A 1.0.")}


def lean(value):
    """A card without its empty parts, which is the form that gets signed."""
    if isinstance(value, dict):
        out = {key: lean(item) for key, item in value.items()}
        return {key: item for key, item in out.items() if item not in ("", None, [], {})}
    if isinstance(value, list):
        return [item for item in (lean(item) for item in value) if item not in ("", None, [], {})]
    return value


class Desk:
    def __init__(self, academy):
        self.academy, self.tools = academy, Tools(academy)

    def card(self, teacher=None):
        """The signed agent card of a teacher, or of the house."""
        site, company = self.academy.site, self.academy.company
        if teacher:
            label = company.training(teacher)
            name, about = f"{teacher['name']} · Securi Fu", f"Training type: {label['kind']['name']}. Subject: {label['subject']}. {teacher['name']} is an AI teacher. You learn to {small(teacher['goal'])} Why: {label['why']} For: {small(label['who'].rstrip('.'))}."
            path, version = f"/a2a/{teacher['id']}", f"{teacher['edition']['number']}"
            taught = [teacher]
            icon = f"{site}/art/small/{teacher['id']}.webp"
        else:
            kinds = [kind["name"] for _, kinds in company.shelves() for kind, _ in kinds]
            name, about = "Securi Fu", f"{len(company.teachers)} teachers for security. They teach people and AI agents with short scenes, and they check what was learned. Training types: {', '.join(kinds)}."
            path, version, taught, icon = "/a2a", f"{__version__}+{self.academy.book.seated[0]}", list(company.teachers.values()), f"{site}/brand/mark.svg"
        card = {
            "name": name, "description": about, "version": version, "provider": {"organization": company.maker, "url": site},
            "supportedInterfaces": [{"url": site + path, "protocolBinding": "JSONRPC", "protocolVersion": VERSION}],
            "documentationUrl": f"{site}/agents", "iconUrl": icon, "capabilities": {"streaming": False, "pushNotifications": False, "extendedAgentCard": False},
            "securitySchemes": {"key": {"httpAuthSecurityScheme": {"scheme": "Bearer", "description": "The key of a registered agent. Lessons and practice work without it."}}},
            "defaultInputModes": ["text/plain", "application/json"], "defaultOutputModes": ["text/plain", "application/json"],
            "skills": [{"id": doc["id"], "name": label["subject"], "description": f"Training type: {label['kind']['name']}. You learn to {small(doc['goal'])} Why: {label['why']} The rule: {doc['rule']}", "tags": [label["kind"]["name"].lower(), *doc["topics"][:7], *doc["covers"]["cwe"][:4]],
                        "examples": [f"Train me with {doc['name']}: {small(label['subject'])}", doc["asked"][0]["q"]]} for doc in taught for label in (company.training(doc),)],
        }
        protected, signature = self.academy.keys.jws(jcs(lean(card)), {"jku": f"{site}/.well-known/jwks.json"})
        return {**card, "signatures": [{"protected": protected, "signature": signature}]}

    def http(self, headers, body, caller, teacher=None):
        """One JSON-RPC request over HTTP. Returns (status, headers, bytes)."""
        kind = {"Content-Type": KIND if KIND in headers.get("accept", "") else "application/json", "Cache-Control": "no-store", "A2A-Version": VERSION}
        number = None
        try:
            message = loads(body, 6_000_000)
        except ValueError:
            return 200, kind, self._error(None, -32700, "Parse error")
        if not isinstance(message, dict) or message.get("jsonrpc") != "2.0" or not isinstance(message.get("method"), str):
            return 200, kind, self._error(None, -32600, "Invalid request")
        number, method, params = message.get("id"), message["method"], message.get("params")
        if not isinstance(number, (str, int)) or isinstance(number, bool):
            return 200, kind, self._error(None, -32600, "Invalid request")
        if headers.get("a2a-version", VERSION).strip() not in ("", VERSION):
            return 200, kind, self._known(number, "version")
        if method == "SendMessage":
            try:
                return 200, kind, json.dumps({"jsonrpc": "2.0", "id": number, "result": {"message": self.send(params, caller, teacher)}}, ensure_ascii=False).encode()
            except Refused as problem:
                return 200, kind, self._error(number, -32602, str(problem))
        if method in ("GetTask", "CancelTask", "SubscribeToTask"):
            return 200, kind, self._known(number, "task")
        if method == "ListTasks":
            return 200, kind, json.dumps({"jsonrpc": "2.0", "id": number, "result": {"tasks": [], "nextPageToken": "", "pageSize": 0, "totalSize": 0}}).encode()
        if "PushNotificationConfig" in method:
            return 200, kind, self._known(number, "push")
        if method == "GetExtendedAgentCard":
            return 200, kind, self._known(number, "card")
        if method == "SendStreamingMessage":
            return 200, kind, self._known(number, "other")
        return 200, kind, self._error(number, -32601, "Method not found")

    def _known(self, number, name):
        code, reason, text = ERRORS[name]
        return self._error(number, code, text, [{"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": reason, "domain": "a2a-protocol.org"}])

    def _error(self, number, code, text, data=None):
        return json.dumps({"jsonrpc": "2.0", "id": number, "error": {"code": code, "message": text, **({"data": data} if data else {})}}, ensure_ascii=False).encode()

    def send(self, params, caller, teacher):
        """Answer one message with one message."""
        message = params.get("message") if isinstance(params, dict) else None
        parts = message.get("parts") if isinstance(message, dict) else None
        if not isinstance(parts, list) or not parts or not all(isinstance(part, dict) for part in parts):
            raise Refused("A message needs parts.")
        context = message.get("contextId") if isinstance(message.get("contextId"), str) and len(message["contextId"]) < 100 else ""
        order = next((part["data"] for part in parts if isinstance(part.get("data"), dict)), None)
        if order is not None:
            if not isinstance(order.get("tool"), str):
                raise Refused(f"Send {{\"tool\": …, \"input\": {{…}}}}. The tools are: {', '.join(self.tools.table)}.")
            text, data = self.tools.call(order["tool"], order.get("input"), caller)
        else:
            question = " ".join(part["text"] for part in parts if isinstance(part.get("text"), str)).strip()
            if not question:
                raise Refused("Send text or data. Files are not accepted.")
            if teacher and (re.fullmatch(r"tr_[0-9a-f]{20}", context) or re.match(r"(?i)\W*(?:please\s+)?(?:train|teach|test) me\b", question)):
                text, data = self.tools.call("talk_to_teacher", {"teacher": teacher["id"], "say": question[:1500], **({"training": context} if context.startswith("tr_") else {})}, caller)
                context = data["training"]
            elif teacher:
                text, data = self.tools.call("ask_teacher", {"teacher": teacher["id"], "question": question[:1500]}, caller)
            else:
                text, data = self.tools.call("find_teachers", {"topic": question[:300]}, caller)
        return {"messageId": secrets.token_hex(12), "role": "ROLE_AGENT", **({"contextId": context} if context else {}), "parts": [{"text": text, "mediaType": "text/plain"}, {"data": data, "mediaType": "application/json"}],
                "metadata": {"edition": digest(teacher) if teacher else self.academy.book.head()[1]}}
