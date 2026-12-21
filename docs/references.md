# Reference map and credits

[Project home](../README.md) · [Exercise catalogue](exercises.md) · [Scoring](scoring.md)

Reviewed 21 December 2026. A code points to the closest topic in a source. These are original exercises and editorial mappings. A passing exercise establishes only the specific result observed in the chosen environment. It cannot establish conformity with a whole framework.

The [Academy crosswalk](../academy/docs/standard.md) maps the 16 local controls. The older specialist workbook retains its original references. Use this register to check the status of project drafts and beta lists when adapting examples.

## How to read the codes

Numbered references use the edition listed below. For example, API1 means item 1 in the 2023 API list. ASI02 refers to agentic applications, AST02 to skills and MCP02 to protocol integrations. The workbook uses short codes so evidence can be traced without reproducing source text. Unnumbered references give broader guidance.

| Key | Source | Why it matters | Exercise examples |
| --- | --- | --- | --- |
| A | [OWASP Top 10, 2025](https://top10.owasp.org/2025/) | Web application risks, including design, supply chain and failure handling. | [CODE-02](exercises.md#code-02), [CODE-03](exercises.md#code-03), [CODE-05](exercises.md#code-05) |
| API | [OWASP API Security, 2023](https://api-security.owasp.org/editions/2023/en/0x11-t10/) | Object and field access, quotas, business actions and inventory. | [API-01](exercises.md#api-01), [API-02](exercises.md#api-02), [API-03](exercises.md#api-03) |
| NHI | [OWASP Non-Human Identities, 2025](https://owasp.org/projects/non-human-identities-top-10) | Workload lifetimes, environment boundaries and offboarding. | [CODE-01](exercises.md#code-01), [CODE-06](exercises.md#code-06), [IAM-02](exercises.md#iam-02) |
| K | [OWASP Kubernetes Top Ten, 2025](https://kubernetes-top10.owasp.org/) | Cluster controls, identities, segmentation and cloud access. | [K8S-01](exercises.md#k8s-01), [K8S-02](exercises.md#k8s-02), [K8S-03](exercises.md#k8s-03) |
| KUB | [Kubernetes security checklist](https://kubernetes.io/docs/concepts/security/security-checklist/) | Workload settings, admission and policy enforcement. | [K8S-03](exercises.md#k8s-03), [K8S-06](exercises.md#k8s-06) |
| CCM | [CSA Cloud Controls Matrix 4.1](https://cloudsecurityalliance.org/research/cloud-controls-matrix) | Shared responsibility, data location, continuity and provider oversight. | [CLOUD-01](exercises.md#cloud-01), [CLOUD-02](exercises.md#cloud-02), [CLOUD-03](exercises.md#cloud-03) |
| ZT | [NIST SP 800-207A](https://csrc.nist.gov/pubs/sp/800/207/a/final) | Identity-based access decisions across clouds. | [CLOUD-01](exercises.md#cloud-01), [CLOUD-04](exercises.md#cloud-04), [CLOUD-06](exercises.md#cloud-06) |
| ID | [NIST SP 800-63B-4](https://csrc.nist.gov/pubs/sp/800/63/b/4/final) | Authenticator management, recovery and session review. | [IAM-01](exercises.md#iam-01), [IR-04](exercises.md#ir-04) |
| SSDF | [NIST SP 800-218, version 1.1](https://csrc.nist.gov/pubs/sp/800/218/final) | Engineering practices, component handling, verification and response. | [CODE-02](exercises.md#code-02), [CODE-04](exercises.md#code-04), [CODE-05](exercises.md#code-05) |
| SLSA | [SLSA specification 1.2](https://slsa.dev/spec/v1.2/) | Source and build provenance. Exercises do not confer a SLSA level. | [BUILD-04](exercises.md#build-04), [BUILD-06](exercises.md#build-06) |
| GEN | [NIST AI 600-1](https://doi.org/10.6028/NIST.AI.600-1) | Evaluation of generative AI, data handling and deployment risks. | [CODE-04](exercises.md#code-04), [MODEL-01](exercises.md#model-01), [MODEL-03](exercises.md#model-03) |
| LLM | [OWASP LLM Top 10, 2025](https://genai.owasp.org/llm-top-10/) | Retrieval, unsupported output, supply chain and consumption. | [MODEL-01](exercises.md#model-01), [MODEL-02](exercises.md#model-02), [MODEL-03](exercises.md#model-03) |
| ASI | [OWASP Agentic Applications, 2026](https://genai.owasp.org/top-10-for-agentic-applications-2026/) | Tool use, delegation and propagation across actions. | [CODE-01](exercises.md#code-01), [CODE-03](exercises.md#code-03), [CODE-06](exercises.md#code-06) |
| AST | [OWASP Agentic Skills, 2026 · v1 public review](https://owasp.github.io/www-project-agentic-skills-top-10/) | Skill origin, permissions, external instructions and changes. | [CODE-06](exercises.md#code-06), [AGENT-01](exercises.md#agent-01), [AGENT-03](exercises.md#agent-03) |
| MCP | [OWASP MCP Top 10, 2025 beta](https://owasp.org/projects/mcp-top-10) | Server contracts, access decisions and investigation. | [AGENT-01](exercises.md#agent-01), [AGENT-02](exercises.md#agent-02), [AGENT-03](exercises.md#agent-03) |
| PAA | [OWASP Personal AI Agents, draft v0.1](https://owasp.github.io/Top-10-for-Personal-Agents/) | Personal harm and recovery. Public review announced 16 December 2026. | [MODEL-04](exercises.md#model-04), [AGENT-01](exercises.md#agent-01), [AGENT-02](exercises.md#agent-02) |
| KEV | [CISA Known Exploited Vulnerabilities](https://www.cisa.gov/known-exploited-vulnerabilities-catalog) | [CISA catalogue mirror](https://github.com/cisagov/kev-data) for checking exploitation status. Exercises use artificial advisories. | [RISK-01](exercises.md#risk-01), [RISK-05](exercises.md#risk-05), [RISK-06](exercises.md#risk-06) |
| CSF | [NIST Cybersecurity Framework 2.0](https://www.nist.gov/cyberframework) | Ownership, exposure decisions, response and recovery. | [RISK-03](exercises.md#risk-03), [RISK-05](exercises.md#risk-05) |
| IR | [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final) | Incident preparation, communication and service recovery. | [BUILD-03](exercises.md#build-03), [RISK-06](exercises.md#risk-06), [IR-01](exercises.md#ir-01) |
| ASVS | [OWASP ASVS 5.0.0](https://asvs.owasp.org/) | Select detailed application requirements for a local review. | Local verification depth |
| GUIDE | [OWASP Security Champions Guide](https://securitychampions.owasp.org/) | Programme sponsorship, engagement and community. | Programme design |
| SAMM | [OWASP SAMM, Education and Guidance](https://owaspsamm.org/model/governance/education-and-guidance/stream-b/) | Consider organisational practices separately from individual awards. | Programme design |
| ORIGIN | [Original project README, 2020](https://github.com/cvlucian/owasp_top_10_maturity_categories_for_security_champions/blob/f6dc45d26a926dac28b3a8853a1f876908845bca/README.md) | The ten contribution areas, original method and belt thresholds. | Programme design |
| SHEET | [Original Google Sheet](https://docs.google.com/spreadsheets/d/1Dfb-wDPqqpTDejEnIxmv9MWyFDD0gUsJf-45zrJ-GKs/edit) | Original G13 calculation and earlier-step rule. The source credits and rights remain in force. | Programme design |

## Decisions about scope

The OWASP Security Champions Guide and SAMM address the programme and its operating environment. A belt in this project belongs to an individual. A test result belongs to one service, build and scope. Do not infer organisational maturity from either one.

PAA10 v0.1 was announced for public review on 16 December 2026. Its [proposed crosswalk](https://github.com/OWASP/Top-10-for-Personal-Agents/blob/main/docs/crosswalk.md) relates personal harm to several technical mechanisms. This edition uses selected risk codes for specific tests. The 1.0 specialist workbook contains the broader mapping and the dedicated MCP checklist. Check the draft and beta references before reusing their identifiers in a later edition.

The time targets, budgets and thresholds inside fictional cases are teaching assumptions. Set your own operational requirements before testing. The 80% participation example and 365-day workbook window are configurable. The example vulnerability alerts use invented records. For an actual incident, verify current supplier details, deployed versions and exposure.

## Origins and reuse

Lucian Corlan and Gareth Dixon presented the original Security Champions work in 2020. The original spreadsheet credits The Sage Group plc or its licensors and reserves rights. The presentations and source workbook keep their own notices. No legacy workbook pages, training slides or third-party control text are incorporated into the new exercises.

The linked projects publish their own terms. The personal agents project identifies Apache 2.0, Agentic Skills lists CC BY-SA 4.0 and the MCP project lists CC BY-NC-SA 4.0. Check the relevant source before copying or distributing third-party material. No blanket licence change is made by this edition. OWASP and employer endorsement are not implied.
