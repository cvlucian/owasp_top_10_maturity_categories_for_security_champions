"""People added and removed by a directory, with SCIM 2.0 (RFC 7643 and 7644)."""

import json
import re

from .canon import loads
from .house import Refused

FIELDS = {name.lower(): name for name in ("userName", "active", "displayName", "name", "externalId", "emails", "name.formatted", "name.givenName", "name.familyName")}
GONE = -1  # Deleted by the directory. For the directory such a person does not exist, while the organisation keeps their records.
USER, LIST, ERROR = "urn:ietf:params:scim:schemas:core:2.0:User", "urn:ietf:params:scim:api:messages:2.0:ListResponse", "urn:ietf:params:scim:api:messages:2.0:Error"


class Scim:
    def __init__(self, academy):
        self.house, self.store, self.site = academy.house, academy.store, academy.site

    def http(self, method, path, query, body, org):
        """One request below /scim/v2. Returns (status, object or None)."""
        try:
            parts = [part for part in path.split("/") if part]
            if parts[:1] == ["Users"]:
                if len(parts) == 1:
                    return self._list(query, org) if method == "GET" else self._add(self._body(body), org) if method == "POST" else self._error(405, "Not here.")
                row = self._row(org, parts[1])
                if method == "GET":
                    return 200, self._user(row)
                if method == "DELETE":
                    self._active(org, row, False)
                    with self.store.tx() as db:
                        db.execute("UPDATE members SET active=? WHERE org=? AND person=?", (GONE, org, row["person"]))
                    return 204, None
                if method == "PUT":
                    doc = self._body(body)
                    return self._change(org, row, self._known(doc))
                if method == "PATCH":
                    return self._change(org, row, self._operations(self._body(body)))
                return self._error(405, "Not here.")
            if method != "GET":
                return self._error(405, "Not here.")
            if parts == ["ServiceProviderConfig"]:
                yes, no = {"supported": True}, {"supported": False}
                return 200, {"schemas": ["urn:ietf:params:scim:schemas:core:2.0:ServiceProviderConfig"], "patch": yes, "bulk": {**no, "maxOperations": 0, "maxPayloadSize": 0}, "filter": {**yes, "maxResults": 200},
                             "changePassword": no, "sort": no, "etag": no, "authenticationSchemes": [{"type": "oauthbearertoken", "name": "Key", "description": "The directory key of your organisation"}]}
            if parts == ["ResourceTypes"]:
                return 200, self._page([{"schemas": ["urn:ietf:params:scim:schemas:core:2.0:ResourceType"], "id": "User", "name": "User", "endpoint": "/Users", "schema": USER}], 1)
            if parts == ["Schemas"]:
                fields = [{"name": name, "type": kind, "multiValued": False, "required": name == "userName", "mutability": "readWrite", "returned": "default", "uniqueness": "server" if name == "userName" else "none"}
                          for name, kind in (("userName", "string"), ("displayName", "string"), ("active", "boolean"))]
                return 200, self._page([{"id": USER, "name": "User", "attributes": fields}], 1)
            if parts == ["Groups"]:
                return 200, self._page([], 1)
            return self._error(404, "There is nothing here.")
        except Refused as problem:
            return self._error(problem.status, str(problem), "uniqueness" if problem.status == 409 and method == "POST" else None)

    def _body(self, raw):
        try:
            doc = loads(raw, 200_000)
        except ValueError:
            doc = None
        if not isinstance(doc, dict):
            raise Refused("Send a JSON object.")
        return doc

    def _error(self, status, text, kind=None):
        return status, {"schemas": [ERROR], "status": str(status), "detail": text, **({"scimType": kind} if kind else {})}

    def _page(self, items, start, total=None):
        return {"schemas": [LIST], "totalResults": len(items) if total is None else total, "startIndex": start, "itemsPerPage": len(items), "Resources": items}

    def _row(self, org, person):
        row = self.store.one("SELECT * FROM faces WHERE org=? AND person=?", org, person)
        if not row or row["active"] == GONE:
            raise Refused("There is no such person.", 404)
        return row

    def _user(self, row):
        return {"schemas": [USER], "id": row["person"], **({"externalId": row["external"]} if row["external"] else {}), "userName": row["email"], "displayName": row["name"],
                "name": {"formatted": row["name"]}, "active": bool(row["active"]), "emails": [{"value": row["email"], "primary": True, "type": "work"}],
                "meta": {"resourceType": "User", "created": row["created"], "location": f"{self.site}/scim/v2/Users/{row['person']}"}}

    def _list(self, query, org):
        wanted = re.fullmatch(r'\s*(userName|externalId|emails\.value|emails\[type eq "work"\]\.value)\s+eq\s+"([^"]{1,254})"\s*', query.get("filter", ""), re.I)
        if query.get("filter") and not wanted:
            return self._error(400, "Filter by userName or externalId with eq.", "invalidFilter")
        field = "external" if wanted and wanted[1].lower() == "externalid" else "email"
        value = (wanted[2] if field == "external" else wanted[2].lower()) if wanted else None
        try:
            start, count = max(1, int(query.get("startIndex", 1))), min(200, max(0, int(query.get("count", 100))))
        except ValueError:
            return self._error(400, "startIndex and count are numbers.", "invalidValue")
        where = f"FROM faces WHERE org=? AND active<>{GONE} AND (? IS NULL OR {field}=?)"
        rows = self.store.all(f"SELECT * {where} ORDER BY created, person LIMIT ? OFFSET ?", org, value, value, count, start - 1)
        return 200, self._page([self._user(row) for row in rows], start, self.store.one(f"SELECT COUNT(*) AS n {where}", org, value, value)["n"])

    def _name(self, doc):
        """The name to show. Directories send it whole or in parts, as an object or as paths such as name.givenName."""
        parts = {**(doc["name"] if isinstance(doc.get("name"), dict) else {}), **{key[5:]: value for key, value in doc.items() if key.startswith("name.")}}
        return " ".join(str(doc.get("displayName") or parts.get("formatted") or " ".join(str(parts[key]) for key in ("givenName", "familyName") if parts.get(key))).split())[:80]

    def _known(self, doc):
        """The attributes that we use. Their names ignore case in SCIM."""
        return {FIELDS[key.lower()]: value for key, value in doc.items() if key.lower() in FIELDS}

    def _add(self, doc, org):
        doc = self._known(doc)
        mails = [item.get("value") for item in doc.get("emails") or [] if isinstance(item, dict)]
        address = doc.get("userName") if "@" in str(doc.get("userName")) else next(iter(mails), None)
        person = self.house.add_member(org, "scim", address, self._name(doc), external=str(doc["externalId"])[:200] if doc.get("externalId") else None)
        if doc.get("active") is False:
            self.house.remove_member(org, "scim", person)
        return 201, self._user(self._row(org, person))

    def _operations(self, doc):
        """The changes in a PATCH request as one flat object. Some directories write True as text."""
        out = {}
        for item in doc.get("Operations") or []:
            action, path = (str(item.get("op", "")).lower(), item.get("path")) if isinstance(item, dict) else ("", None)
            if action not in ("add", "replace", "remove") or not isinstance(path or "", str):
                raise Refused("Send operations with add, replace or remove.")
            if action != "remove":
                out.update({path: item.get("value")} if path else item.get("value") if isinstance(item.get("value"), dict) else {})
            elif (path or "").lower() == "externalid":
                out[path] = ""
        return self._known(out)

    def _change(self, org, row, changes):
        name = self._name(changes)
        if name and name != row["name"]:
            self.house.call_member(org, row["person"], name)
        for key, value in changes.items():
            if key == "active":
                self._active(org, row, value is True or str(value).lower() == "true")
            elif key == "userName" and str(value).lower() != row["email"]:
                raise Refused("The address cannot be changed here. Remove the person and add them again with the new address.")
            elif key == "externalId":
                with self.store.tx() as db:
                    db.execute("UPDATE members SET external=? WHERE org=? AND person=?", (str(value)[:200] or None, org, row["person"]))
        return 200, self._user(self._row(org, row["person"]))

    def _active(self, org, row, wanted):
        if wanted and not row["active"]:
            if self.store.one("SELECT email FROM people WHERE id=?", row["person"])["email"] != row["email"]:
                raise Refused("This person has closed the account or uses another address now. Delete the person and add them again.", 409)
            self.house.add_member(org, "scim", row["email"], row["name"])
        elif not wanted and row["active"]:
            self.house.remove_member(org, "scim", row["person"])


def dump(doc):
    return json.dumps(doc, ensure_ascii=False).encode()
