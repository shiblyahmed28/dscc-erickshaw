# GAPS — X18

Missing features, unclear rules and decisions for DSCC. Nothing here was changed in the code.

| ID | Found in | What | Options | Recommendation |
| --- | --- | --- | --- | --- |
| G-001 | T0 | The X18 brief lists X10.8 (homepage) as not built and out of scope, but it was built on 2026-12-13, and W26 covers the homepage. | (a) test the homepage as built · (b) leave it out | (a), as `TEST_PLAN.md` says |
| G-002 | T0 | Keycloak refuses brackets and similar signs in a person's name (found as B-002). Officers and citizens type names freely, so a name such as "Karim (Rahim)" may give a general error. **Not tested yet.** | clear field message, or clean the name sent to Keycloak | **T6: probed on real Keycloak; it did fail (B-012). Fixed by cleaning the copy sent to Keycloak.** Closed |
| G-003 | T0 | The brief asks for officers in "Zone 1 and Zone 5"; the system has four operating zones (Z1 to Z4). | (a) use Z1 and Z4 · (b) DSCC confirms a fifth zone and its boundary | (a); the QA seed does this. **Decided 2026-12-21 (the human): there is no Zone 5; Z1 to Z4 are the zones. Closed.** |
| G-004 | T0 | A registration can reach COLLECTED with only the Blue Book: the plate and card are printed on request, and the handover lists only what exists (the demo data has 40 such vehicles). | (a) keep · (b) require the plate and card before handover | ask DSCC; kept as is |
| G-005 | T1 | Keycloak password policy (12 characters, upper, lower, digit, history 5, 180 days) is set in the realm file; no test exercises it. | (a) leave to the realm · (b) add a Keycloak test in T6 | T6 |
| G-006 | T2 | The brief names "tariff/fee changes where a second approver is configured", but no such setting or approval step exists for fees. | (a) not wanted · (b) add a second-approver step for fee changes (a business rule, so DSCC decides) | ask DSCC |
| G-007 | T2 | The permission matrix is GET only; the portal routes for manufacturers are refused to every other role by a check inside the view, not by a permission code (listed in `SECOND_CHECK` in the test). | accept · or add the code to the registry | T6: the fuzz and the matrix show no leak; the checks inside the views hold. Accepted for DSCC to confirm |
| G-005 update | T1 | closed in T2 follow-up: `make check-realm` (part of `make ci`) keeps the realm's password policy and brute-force protection from being weakened silently. | | done |
| G-008 | T3 | `manufacturer.spec.ts` refuses to run while any manufacturer or model committee is active, so on a seeded database it never runs (it did not run in T0 or T3). | (a) make it retire and re-seat like licensing.spec (T3 follow-up) · (b) run it on an unseeded database | next session |
| G-009 | T6 | The officer and citizen apps (the React pages) carry no Content-Security-Policy; only the homepage has one, by design (an inline script of the app would be blocked). React escapes text, and no page uses `dangerouslySetInnerHTML`, so this is hardening, not an open hole. | (a) leave · (b) add a policy with a script hash or nonce to the app locations | (b) as its own task |
| G-010 | T6 | OWASP ZAP, semgrep and trivy are not installed here, and `schemathesis` is not in the image. | install and run in T9 if the machine allows | not run |
