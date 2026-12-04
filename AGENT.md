# AGENT.md — Tool Calendar contributor contract
## A. Purpose
1. This file guides AI contributors and human reviewers.
2. The project plans daily work using SMART checklists.
3. Each major goal expands into exactly four actionable sub-tasks.
4. Google Calendar event descriptions contain the TODO list.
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
14. Read `docs/api.md` for HTTP interfaces and gRPC status.
15. Read `docs/data-format.md` for event and goal formats.
16. Read `docs/use-cases.md` for end-to-end user flows.
17. Read `docs/deployment.md` for human-run deployment.
18. Read `conversations/` only when extra history is needed.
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
29. When a safe, reversible default exists, label it as a default.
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
58. Each function should be approximately 50 lines or fewer.
59. Extract helpers when a function exceeds that size.
60. Components count as functions under this guideline.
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
78. Avoid duplicate calendar creation via stable goal markers.
79. Separate proposed plans from committed events.
80. Keep network behavior explicit at call sites.
81. Separate optional AI from deterministic SMART generation.
82. Do not require an AI API key for core functionality.
83. Do not add new dependencies without explaining their role.
84. Never introduce long-lived secrets in browser JavaScript.
85. Keep package imports consistent after file moves.
## F. Product invariants
86. Exactly four TODO items per major goal.
87. Every TODO names a specific action.
88. Every TODO defines a measurable deliverable.
89. Every TODO has a realistic duration allocation.
90. Every TODO has a deadline in the planned interval.
91. Total duration equals the parent goal estimate.
92. Preserve the original goal outcome.
93. Show suggestions before writing Google Calendar.
94. A preview never performs a Calendar write.
95. Creating an event requires a direct user action.
96. Editing existing events requires explicit confirmation.
97. Existing descriptions are preserved outside managed markers.
98. Changes should not silently alter event title or timing.
99. Existing busy events block conflicting proposals.
100. Respect the end of the configured work window.
101. Refuse stale or overlapping time slots on commit.
102. Default to a non-AI SMART template.
103. Optional AI may only receive necessary goal text.
104. Explain that description TODOs are text, not Google Tasks.
105. Never imply that a text checkbox auto-syncs task completion.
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
125. Cover goal-priority ordering and available windows.
126. Cover duplicate-event prevention.
127. Cover description merge without losing user notes.
128. Cover stale-update refusal.
129. Cover offline planning without Google credentials.
130. Cover API behavior with mocked network services.
131. Keep tests independent from production Google accounts.
132. Run Python tests before claiming backend success.
133. Run frontend typecheck and build before claiming web success.
134. Report the actual command and relevant result.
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
161. Run formatting, tests and frontend build if possible.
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
171. The daily sync targets only the December 2026 sheet until scope changes.
172. The next day's scheduled job logs the previous completed calendar day.
173. Do not infer task completion from calendar attendance or scheduling.
174. Leave the Hiệu suất column E untouched for human assessment.
175. Preserve old values and formulas outside newly appended rows.
176. Use stable sync keys so retries cannot duplicate past events.
177. Never commit private spreadsheet IDs or the OAuth token to public source.
178. Local systemd timers must not be described as active until installed.
