# Opening Paystack and using keys across apps

Checked 2 December 2026 against Paystack's own help centre. Confirm current requirements in
the dashboard before submitting.

## 1. Create the account

1. Go to `https://dashboard.paystack.com/#/signup` and create a free account.
2. Choose **Nigeria** and a business type.

| | Starter Business | Registered Business |
|---|---|---|
| Who | Not yet registered with CAC | CAC-registered company or business name |
| Nigeria requirement | Government ID, BVN, personal bank account, owner details. Names must match | CAC documents, TIN, directors, proof of address, BVN consent via iGree |
| Collection limit | **₦8,000,000** (then payments pause) | No limit |
| Transfers, terminals, identity verification | Not available | Available |

For a first launch, **Starter** is enough to take real payments under the limit. Upgrade in
Dashboard → Compliance → Profile when you register the business.

### SCUML warning

Paystack requires a **SCUML certificate** for listed businesses, including car dealers,
car importers, and consultants/consulting companies. CheckMoto sells inspection reports,
not cars, but it could be classified as consulting. Ask Paystack support before activation
whether SCUML applies. If it does, register at `https://scuml.org/registration2/`.

## 2. Test mode first

Test mode works before activation. Use the **test public/secret keys** and Paystack test
cards. Live keys appear only after the business is activated.

Our backend already supports test mode and a local mock:

```
PAYSTACK_PUBLIC_KEY=pk_test_...
PAYSTACK_SECRET_KEY=sk_test_...
CHECKMOTO_PAYMENTS_MOCK=false
CHECKMOTO_FRONTEND_URL=https://checkmoto.web.app
```

Never put the secret key in the web app or a repository.

## 3. One key set per business, not per app

A Paystack **business** has one pair of test keys and one pair of live keys, plus one
webhook setting. The public key is publishable; the secret key is server-only.

If you build more apps, you have two clean choices:

| Situation | What to do |
|---|---|
| Same legal business, same payout, and you want one report of all payments | Use the **same business and keys**. Tag each payment with `metadata.app` and a reference prefix (`cm_`, `xyz_`). One webhook routes by that tag |
| Different brand, separate payout, separate records, or a different legal entity | Dashboard → business switcher → **Add a Business**. Use **Duplicate** when the same legal entity and documents apply. Each business gets its own keys, webhook and settlement account |

Do **not** reuse one live secret key across unrelated businesses. A leak then compromises
every app, refunds and reconciliation get mixed, and a provider suspension hits all of them.

Paystack **Split Payments** is for routing portions of a payment to different bank accounts.
It is not a way to separate app credentials.

### Recommendation for CheckMoto

- Start with **one business**: CheckMoto. Use `metadata.app = "checkmoto"` and `cm_`
  references.
- If you later launch a separate product with its own name or payout, add a **new business**
  and new keys. Do not share the CheckMoto live secret.

## 4. Connect it to CheckMoto

1. Copy the live secret key into Render as `PAYSTACK_SECRET_KEY`.
2. Set `CHECKMOTO_PAYMENTS_MOCK=false`.
3. Set the webhook URL to `https://checkmoto-api.onrender.com/api/payments/webhook`.
4. Add the live public key to the web build when the checkout UI lands.
5. Add the business name, RC/BN and address to the legal pages.
6. Find your Firebase UID in Firebase Console → Authentication, then set
   `CHECKMOTO_ADMIN_UIDS=<uid>` so `/admin` works.

## 5. Fees (Nigeria, local cards)

- **1.5% + ₦100**, the ₦100 is waived under ₦2,500, and the fee is capped at **₦2,000**.
- Settlement is automatic, next working day (T+1).
- International cards: 3.9% + ₦100.

At the current prices:

| Sale | Fee | Net |
|---|---|---|
| ₦2,000 single | ~₦30 | ~₦1,970 |
| ₦7,000 five-pack | ~₦205 | ~₦6,795 |
| ₦16,000 ten-pack | ~₦340 | ~₦15,660 |

Fees are approximate and should be confirmed on the pricing page.
