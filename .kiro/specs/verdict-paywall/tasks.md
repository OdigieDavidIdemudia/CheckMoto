# Verdict paywall and checkout — tasks

- [ ] 1. Add `locked_fields` to `GradeResponse` and `PersistedGrade`; keep `paid`.
- [ ] 2. Add `_apply_paywall(payload, paid)` in `app/main.py` and use it in
      `grade_inspection`, `grade_with_uploads` and `get_inspection`.
- [ ] 3. Verify the first promo verdict is still full; second is redacted.
- [ ] 4. Add `tests/test_paywall.py` covering first/second, direct detail access, pack
      credit, unlock, single payment and delete-after-payment.
- [ ] 5. Add `paid`/`lockedFields` to `VerdictView` and render the locked panel.
- [ ] 6. Hide fair offer, findings, script and download/share when unpaid.
- [ ] 7. Add the “Use 1 credit” action when the wallet has a credit.
- [ ] 8. Add “Verdict credits” to Settings with Buy 5 / Buy 10.
- [ ] 9. Handle `?payment=<reference>` after auth: verify, clear the query, reopen the
      inspection when present.
- [ ] 10. Single unlock uses `SINGLE_VERDICT_NGN`; no hardcoded price.
- [ ] 11. Run `python tests/test_paywall.py`, `python tests/test_promo.py`,
      `python tests/test_api.py`, `tsc`, `npm run build`.
- [ ] 12. Test the mock checkout return end to end and report the final paid/locked state.
- [ ] 13. Do not enable the promo in Render. Do not add a payment SDK.

## Hard stop
If any locked field can be read directly from the API without an entitlement, stop. Fix the
server, not the UI.
