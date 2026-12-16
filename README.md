# GoCart – Multi-Vendor E-Commerce Platform

An editorial marketplace built from the original Python/vanilla JavaScript application. The storefront includes a responsive product catalogue, independent storefronts, services, tasks, saved products, cart, delivery addresses, coupons, checkout, order tracking, seller inventory and fulfilment, support, and staff operations.

## Run and validate

Requires Node.js 20+ and Python 3.9+. There are no runtime npm dependencies.

```sh
npm install
npm run dev       # http://localhost:8000
npm test          # meaningful local-data workflow and permission tests
npm run build     # validates source/assets and creates dist/
```

The Vercel project `workcoretech-4423/gocart-multivendor` is linked to `huzaifa61/gocart-multivendor`, with production builds from `main`. `vercel.json` configures the static output, deep-link fallback and retained Python API routes.

## Architecture

- `public/app.js`: original application views, permission-based staff tabs and delegated interactions, extracted from the original HTML.
- `public/storefront.js`: GoCart storefront, accessible navigation, detail pages, cart/checkout, account, workspace selection, dashboards and animations.
- `public/commerce.js`: four-step checkout, predefined payment options, failure/retry states, seller-wise confirmation, order detail views, six-stage tracking, cancellations, returns and paginated sample PDF invoices.
- `public/discovery.js`: expanded gallery, zoom, specifications, PIN checks, size guides, faceted filters, recent searches, browsing history and vendor operations.
- `public/catalogue.json`: 100 additional curated product records with 247 locally hosted gallery images, licensed sample data, variants, specifications and seller relationships.
- `public/data.js`: structured browser data adapter implementing the original API contracts, transactional updates, role scoping, per-workspace carts and localStorage persistence.
- `public/seed.json`: original non-sensitive sample records. Passwords and password hashes are excluded. A non-destructive versioned migration enriches the catalogue to 120 products and eight independent retail stores, alongside the original tutoring provider. Existing orders, carts and seller edits are preserved.
- `public/assets`: locally hosted WebP photography with source credits and license in `credits.json`.
- `api/_app.py`, `api/index.py`, `server.py`: retained original Python API, plus safe static file delivery during local development.
- `tests/marketplace.test.cjs`: catalogue, checkout, totals, stock, cancellation, fulfilment, CRUD, persistence, bookings, offers, support, moderation and permissions.

## Preview workspaces

The default customer is **Saad Shaikh (SS)**. Open **Interactive Preview** for the customer, Asha's Handmade seller, administrator, additional stores and limited staff roles. Changes are shared across role views in the same browser. Different browser installations have independent workspaces.

Cart stock is validated again at checkout, and a failed order rolls back all changes. Orders are split by store, while the discount and shipping are allocated so order totals match the checkout total exactly. Currency is preserved; complete the current bag before adding products from another currency. `WELCOME10` discounts the subtotal by 10%. Standard delivery is free above INR 2,500 or IDR 500,000, otherwise INR 99 or IDR 25,000. `FREESHIP` waives standard delivery. Express delivery costs INR 199 or IDR 45,000. The sample included-tax component is illustrative (18/118 of discounted item value), never added again to the total.

**All transactions, orders, inventory, roles and analytics are preview records.** No payment credentials are collected, no payment gateway is contacted, no emails are sent and no goods are shipped. Role selection is an exploration feature, not production authentication or a secure multi-user backend. Customer reviews are not prepopulated; previews can add a review after delivery or a completed booking.

## Payment and order exploration

Checkout steps are Contact → Delivery → Payment → Review. Contact information, saved addresses, selected delivery, payment option and coupon persist in the current customer workspace. India addresses require a six-digit PIN and Indonesia addresses a five-digit postal code; codes beginning with 99 are an intentionally unsupported preview area. Delivery addresses must match the currency/market of the bag.

UPI, cards, net banking, digital wallets and cash on delivery each use predefined test choices. No raw card number, CVV, account number, UPI ID, OTP or real wallet credential is requested or retained. Select a successful, declined or timed-out outcome at the payment stage. Failed attempts preserve stock and the bag. Successful attempts receive idempotent transaction references and persistent seller-wise order records.

Orders progress through Placed → Confirmed → Packed → Shipped → Out for Delivery → Delivered. Customers can preview the next tracking stage, while sellers can manage their own shipments. Cancellation is available before shipping. Eligible returns can be requested within the product’s return window and approved or declined by its seller. Cancellations and approved returns restore stock, update preview refunds and reverse relevant commission. Order confirmations and individual orders provide a downloadable sample PDF invoice, explicitly marked as neither a genuine payment nor a tax invoice.

The automated suite covers 37 connected scenarios, including preservation of version 1 workspace data, exact multi-vendor totals, failure/retry, idempotency, cash on delivery, scoped order access, stock changes, returns, vendor suspension and saved browsing history.

## Future backend reconnection

The normal experience uses the local adapter and never calls an unavailable backend. The original request transport remains in `app.js`; an integration can explicitly enable it with `window.GOCART_USE_BACKEND = true` before loading the app. Full live commerce requires mapping the enhanced cart, checkout and workspace features to a persistent backend, authenticated identities, verified seller data and a payment integration. The original Python API uses SQLite; Vercel `/tmp` data is temporary and must not be treated as durable production storage. Set a strong `SESSION_SECRET` when reconnecting the original authentication API.

Product imagery illustrates the sample catalogue; it does not imply endorsement or inventory availability. Editorial photography is used under the [Unsplash License](https://unsplash.com/license). The added product dataset and imagery are from [DummyJSON](https://github.com/Ovi/DummyJSON), whose MIT license is included at `public/assets/catalogue/LICENSE.txt`; detailed source URLs are retained in `public/assets/catalogue/credits.json`. Product brands do not endorse this preview. Prices, seller identities and operational data are for exploration.
