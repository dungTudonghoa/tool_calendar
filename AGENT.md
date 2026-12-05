# AGENT.md — Tool Calendar contributor contract
## A. Purpose
1. This file guides AI contributors and human reviewers.
2. The active product is a ChatGPT Web data bridge and learning notebook.
3. Google Calendar and Google Sheets are authoritative source systems.
4. The bridge prepares context for at most five daily tasks with four Todo actions each.
5. Human users review suggestions before Calendar writes.
6. This repository is a single-user, local-first MVP.
7. Follow explicit user instructions over assumptions.
8. Do not expand the product scope without explicit approval.
## B. Mandatory reading order
9. Read this `AGENT.md` first for constraints and project context.
10. Read `docs/architect.md` for architecture and boundaries.
11. Read `src/` for executable behavior and source of truth.
12. Read `tests/` for contracts and regression examples.
13. Read `docs/decisions/` for Architecture Decision Records.
14. Read docs/api.md for implemented HTTP JSON interfaces; gRPC is not implemented.
15. Read `docs/data-format.md` for event and goal formats.
16. Read `docs/use-cases.md` for end-to-end user flows.
17. Read `docs/deployment.md` for human-run deployment.
18. Read conversations/ only when the task genuinely needs earlier rationale.
19. Optional supplementary docs: `docs/requirement.md`.
20. Optional supplementary docs: `docs/design.md`.
21. Read files before editing them, not after.
22. Confirm branch and commit head before any repository write.
23. If documentation conflicts with code, trust the code.
24. Record the discrepancy and propose a documentation correction.
25. If tests conflict with code, investigate the intended behavior.
26. Never infer behavior from a README alone.
## C. Decision policy
27. Explicit requirements take priority over implicit preferences.
28. Ask when a blocking product choice is genuinely ambiguous.
29. When a safe, reversible default exists, label it; never assume authorization.
30. Do not invent Google API capabilities.
31. Do not invent event IDs or OAuth authorization state.
32. Do not invent data that was not supplied or retrieved.
33. Document WHY a decision was made, not just WHAT changed.
34. Record architecture-changing decisions as ADRs.
35. Prefer small, reversible pull requests to broad rewrites.
36. Distinguish proven facts from assumptions.
37. Distinguish planned work from implemented work.
38. Do not claim tests passed unless they were run.
39. Do not claim Calendar writes succeeded without API evidence.
40. Avoid unrelated refactors when fixing a scoped defect.
41. Never modify live calendar data merely to demonstrate a feature.
## D. Documentation policy
42. Documentation is Markdown-first.
43. Architecture and processes use Mermaid diagrams.
44. No binary Word, PDF, images or proprietary docs as primary docs.
45. Store diagrams as fenced Mermaid text.
46. Keep filename references and import paths accurate.
47. Update documentation in the same PR as behavior changes.
48. Keep code examples runnable or clearly marked illustrative.
49. Describe API errors and authorization requirements.
50. Keep deployment steps reproducible by a human.
51. ADRs use Status, Context, Decision and Consequences.
52. Explain rejected alternatives when relevant.
53. Preserve meaningful historical context without secrets.
54. Never embed credentials, access tokens or personal events in docs.
55. Prefer links to authoritative external specifications.
## E. Code rules
56. Code is the source of truth.
57. Prefer descriptive names and small, composable functions.
58. Each Python function must span no more than 50 physical source lines.
59. Extract cohesive helpers before committing any function over this limit.
60. Enforce the function-size rule via tests/test_repo_structure.py.
61. Comments explain WHY; readable code explains WHAT.
62. Avoid redundant line-by-line narration comments.
63. Respect existing module responsibilities.
64. Keep framework-specific code outside pure planning logic.
65. Keep Calendar API calls outside core domain functions.
66. Keep storage concerns outside schedule selection logic.
67. Keep vanilla HTML/CSS/JS presentation separate from API transport.
68. Put executable code under `src/`.
69. Put Python package under `src/tool_calendar/`.
70. Put vanilla HTML/CSS/JS assets under `src/tool_calendar/static/`.
71. Put automated checks under `tests/`.
72. Never re-introduce Streamlit.
73. Prefer plain data types at module boundaries.
74. Validate all user-controlled values at API boundaries.
75. Normalize timezone-aware timestamps before comparisons.
76. Use Asia/Ho_Chi_Minh for user-facing scheduling.
77. Preserve Google Calendar event metadata on updates.
78. Use existing state checks to prevent accidental Calendar overwrites.
79. Separate proposed plans from committed events.
80. Keep network behavior explicit at call sites.
81. Use deterministic Python processing; ChatGPT Web handles task reasoning.
82. Do not require OpenAI API keys or separate GPT login for this bridge.
83. Do not add new dependencies without explaining their role.
84. Never introduce long-lived secrets in browser JavaScript.
85. Keep package imports consistent after file moves.
## F. Product invariants
86. Each staged AI proposal must contain exactly four nonempty Todo actions.
87. Staged descriptions use Kq:, then Todo:, and four - bullet lines.
88. The bridge stages at most five daily tasks for one day.
89. Proposed windows must have timezone-aware timestamps and a valid duration.
90. Staging is SQLite-only; it NEVER writes Google.
91. Only a user-confirmed approval endpoint may write Google Calendar.
92. Use Google Calendar to browse events; no redundant event-list screen.
93. Display staged suggestions and preserve user edits before approval.
94. Context Builder filters personal data, caps bytes and excludes credentials.
95. Learning requires explicit outcome feedback; approval is not proof of success.
96. Learning uses evidence counts, not fine-tuning or weight updates.
97. Feedback can be deleted and low-quality patterns disabled.
98. Never promise background ChatGPT Web autonomy without an authorized mechanism.
99. Reject stale or overlapping Google Calendar writes.
100. Keep Google Sheet column E human-controlled; unknown efficiency remains unknown.
101. Retain old REST endpoints until an explicitly authorized removal.
102. Do not reintroduce manual goal-planning or duplicate Calendar browsing UI.
103. Never expose the local DB, remote terminal or secrets through a public API.
104. Todo lines are description text, NOT Google Tasks items.
105. Do not claim text checkbox state synchronizes execution progress.
## G. Security and privacy
106. OAuth Client ID and tokens must never enter git.
107. The Google refresh token stays on the user's local machine.
108. Keep configuration files outside source control.
109. Run development backend on 127.0.0.1 by default.
110. Do not expose FastAPI publicly without authentication work.
111. Use OAuth state validation in browser redirects.
112. Do not store access tokens in localStorage.
113. Use the least scope necessary for Calendar access.
114. Handle missing credentials with clear user-facing errors.
115. Do not print secret-bearing OAuth redirect URLs in logs.
116. Do not include personal event descriptions in test fixtures.
117. Do not leak exception details from upstream APIs to clients.
118. Use fake event records for integration tests.
119. Never commit `.env`, `credentials.json` or `token.json`.
120. Avoid automatic Calendar mutations on import or startup.
## H. Test and review expectations
121. Add or update unit tests for changed domain rules.
122. Cover exactly four steps and total allocated duration.
123. Cover timezones and all-day blocking events.
124. Cover overlapping and transparent calendar events.
125. Test the cached-task-only feedback picker and read-only context paths.
126. Cover duplicate-event prevention.
127. Cover description merge without losing user notes.
128. Cover stale-update refusal.
129. Cover offline planning without Google credentials.
130. Mock Google in tests; do not use the real user's private Calendar data.
131. Keep tests independent from production Google accounts.
132. Run Python tests before claiming backend success.
133. Run Python tests and node --check for vanilla JS.
134. No npm install or frontend build step is required for plain HTML/CSS/JS.
135. Record known gaps explicitly when execution is unavailable.
136. Review diff for secrets before opening a pull request.
137. Check README instructions against project paths.
138. Prefer deterministic fixtures over clock-dependent tests.
## I. Human / AI collaboration protocol
139. Human runs or debugs on the real target machine.
140. Human supplies relevant logs and command output.
141. Useful evidence includes stack traces and server logs.
142. For system-level issues human may provide dmesg output.
143. Include reproduction steps and expected behavior.
144. AI analyzes evidence and identifies likely root causes.
145. AI proposes the smallest safe fix and its rationale.
146. AI may prepare code and tests in a reviewable branch.
147. Human reviews proposed changes and verifies locally.
148. Human decides when to apply, merge or deploy.
149. Never present an unverified hypothesis as a confirmed fix.
150. Never assume permission to write to production Calendar.
151. Request redacted logs instead of keys or tokens.
152. Track unresolved issues in documentation or the PR.
153. Report tested versus untested components separately.
## J. Contribution workflow
154. Start from the current remote branch head.
155. Prefer a feature branch over direct main changes.
156. Inspect existing source and tests before refactoring.
157. Identify exact scope and acceptance conditions.
158. Prepare a small implementation plan if non-trivial.
159. Implement code first, then synchronize documentation.
160. Add or adjust tests at behavior boundaries.
161. Run syntax checks, Python tests and repository-policy checks.
162. Review generated artifacts and dependency changes.
163. Commit a focused explanation of WHY and WHAT.
164. Open a pull request with scope, tests and limitations.
165. Leave the PR unmerged until human review.
166. Avoid rewriting history without explicit permission.
167. Keep conversational history optional and concise.
168. Ask for new scope rather than silently appending features.
169. When blocked, report the evidence and needed human action.
170. Prefer correctness, privacy and reviewability over speed.
## K. Daily Google Sheets journal
171. The approved Sheets journal currently targets only the December 2026 tab.
172. The next day's scheduled job logs the previous completed calendar day.
173. Do not infer task completion from calendar attendance or scheduling.
174. Leave the Hiệu suất column E untouched for human assessment.
175. Preserve old values and formulas outside newly appended rows.
176. Use stable sync keys so retries cannot duplicate past events.
177. Never commit private spreadsheet IDs or the OAuth token to public source.
178. Local systemd timers must not be described as active until installed.
