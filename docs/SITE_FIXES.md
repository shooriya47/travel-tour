# Website fixes, December 2026

## Before and after

| # | Item | Before | After |
|---|---|---|---|
| 1 | Header on white pages | Phone and email were white on white | Dark text whenever the header is white. The menu word also no longer disappears while its dropdown is open |
| 1 | Logo on white header | Already swapped to `logo-light-bg-sm.webp` | No change needed |
| 2 | Mobile menu | Faded in, so the page showed through it and the menu and close icons overlapped | Solid from the first frame. The menu button, bottom bar and WhatsApp button hide while it is open. Extra space below the last link |
| 3 | Privacy Policy, section 4 | Internal "Note for owner/legal review" was public; the page description also said "Draft" | Both removed. No retention period is stated until you confirm one |
| 4 | Terms page | 404 | `/terms-and-conditions/`, linked in the footer and beside every enquiry form |
| 4 | `/about/`, `/contact/` | 404 | Permanent redirects to `/#about` and `/#contact` |
| 5 | Empty packages page | "No active packages published here yet" plus filters with nothing to filter | Explains how custom trips work, leads to `/plan-your-trip/`, and suggests three destinations. Honeymoon and Family links preselect that style in the planner |
| 5 | Homepage claim | "each linked to available tour packages" | Removed. The packages section changes its heading when no packages exist |
| 5 | Honeymoon links | Header and footer went to different pages | All go to `/tour-packages/?category=honeymoon` |
| 6 | Invisible content on load | Headings, the 404 card and planner step 1 started at opacity 0 | Fully visible at once |
| 7 | `robots.txt` | Published the admin address | Removed. Admin pages send `X-Robots-Tag: noindex, nofollow` |
| 8 | Visa Assistance | One small card beside empty space | Three cards matching the Umrah section. Admin visa records show underneath when you add them |
| 9 | Destination text | Named tourism boards and was cut off mid-sentence | New text for all 20 destinations. Cards grow to fit, so nothing is cut off |
| 10 | Dropdown subtitles | Dark grey on navy | `#cbd5e1` on navy |
| 11 | WhatsApp button | Overlapped content between 601 and 768px | Hidden up to 768px, where the bottom bar shows instead |
| 12 | Enquiry forms | Travellers allowed 0; past dates accepted; uneven grid | Minimum 1; past dates blocked in the browser and on the server, on every form; date and travellers sit side by side |
| 13 | Breadcrumbs, buttons, eSIMs, icon | Mixed styles and spellings | One shared breadcrumb, one secondary hero button style, "eSIMs" everywhere, clipboard icon |
| 13 | Reviews | Section hidden with no guidance | Still hidden until you approve a real review. Instructions are in the template |
| 14 | Structured data | Present, but output as `application/json`, which search engines ignore | Correct `application/ld+json`, with the licence number added. Breadcrumb data had the same fault and is fixed |
| 15 | Empty `<img src="">` | Not found in the code or on any rendered page | A test now guards against it |
| 16 | Keyboard and screen readers | Dropdowns did not report open or closed, and Escape did nothing | Enter, Space, arrow keys and Escape work. States and labels are announced |
| 17 | Repeated notices | Two or three per page | One per page |

## Design

- Header: logo, pill menu, phone and email, "Plan a trip" button, and wide menus for Tourism and Services.
- Homepage search: tabs for Flights, Umrah, Holidays, Visas and Hotels. Each opens its own form with the details already
  filled in. Only travel details go in the address, never names or phone numbers.
- Destination cards are photo-led. On phones the homepage row swipes sideways.
- The wide logo (`logo-wide-dark-bg.webp`, `logo-wide-light-bg.webp`) is used in the header, phone menu and footer.
- Visas page: countries by region with search, documents, stay and decision time, plus a file checklist that opens
  WhatsApp with the visitor's list. Everything is edited in Django Admin under **Visa Countries**:
  - One rate: fill in **Price**. Several visas: add lines under **Visa options and rates**. Blank shows "Ask us".
    The rate column appears once at least one rate is saved.
  - Country, documents, decision time and order can be changed in the same place. **Notes** are for staff only.
  - Tick **child rate** for children's prices and use **added to the rate** for text such as "+ service charges". The list
    shows the lowest adult rate.
  - `python manage.py load_visa_rates --apply` adds opening rates where there are none. They match another Karachi agency's
    public rates on 30 December 2026, so confirm each with the supplier. The preview site has them; the live site gets them
    only when the update is run with `LTT_RATES=yes`.
  - Rules were read on the official pages on 30 December 2026. Each country stores its links under content sources.
    The United States, Canada and Australia state no times because those pages were not checked. Look again every few months.
  - `python manage.py load_visa_countries --apply` adds missing starter countries and never changes staff entries or sets a price.
    Add `--refresh` to update the rules of starter countries that staff have never saved.
  - Flags come from flag-icons (MIT licence, see `images/flags/LICENSE.txt`).
- Destination pages link to flights, hotels, visas and eSIMs for that place, and suggest four other places.
- Service forms sit beside "What happens next" and the contact details.
- WhatsApp buttons open with a message about the page the visitor is on.
- Common questions on the homepage repeat what the Terms already say. Change both together.
- Type: Archivo for headings and Manrope for text, both served from this site instead of Google.

## Putting it live

Quick way, in the cPanel Terminal (Spaceship: Hosting Manager, Manage, Files and Storage, Access Terminal):

```
curl -fsSL https://raw.githubusercontent.com/shooriya47/travel-tour/main/deploy/update_spaceship.sh | bash
```

It backs up first, stops if the server's code was edited by hand, checks the live site and restores the old version if
that check fails. For a later release, change `RELEASE` in the script and the `?v=` number on the CSS and JS links.

The domain stays on Spaceship (cPanel), so www.letstravels.com changes only when the files there are updated. A push to
`main` updates the preview at https://travel-tour-plum.vercel.app, which has its own database. Without a terminal, the destination text can be updated in
Django Admin: Destinations, select all, "Use the new website text". On a cPanel host:

1. Back up the live database and the current site files.
2. Copy the changed files over the project, keeping the same folders. Leave `.env` alone.
3. Run these in the project folder:

```
python manage.py migrate
python manage.py refresh_destination_copy
python manage.py refresh_destination_copy --apply
python manage.py collectstatic --noinput
```

4. Restart the Python app, then open the site and press Ctrl+F5.

`migrate` only updates the "eSIMs" label; it does not alter any tables. The first `refresh_destination_copy` is a
preview. The second saves, and skips anything staff have edited in Admin.

After that, change `DJANGO_ADMIN_URL` in `.env` to a new private path. The old one was public in `robots.txt`.

## Needs your decision

**Privacy Policy**
- How long are enquiry records kept? Add the answer to section 4 of `privacy_policy.html`.

**Terms & Conditions** (the page makes no promises on these points; have a lawyer read it before launch)
- Section 3: how long is a quotation valid, and is a deposit needed?
- Section 5: do you charge your own cancellation or change fee?
- Section 6: refund method, processing time and any non-refundable fees.
- Section 7: are visa service fees refundable after a refusal?
- Not included: liability limits, governing law and dispute handling.

**Reviews**
- Add real ones in Django Admin under Customer reviews and tick "Is approved".
