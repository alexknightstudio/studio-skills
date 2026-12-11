# Bringing in a list

`import` reads a CSV file: the kind you get from "Export" in a form tool, a spreadsheet, or another client system. It adds one client per row and skips anyone already in the tracker (same email, or same name and date), so running it twice is safe.

```bash
python3 SKILL_DIR/scripts/crm.py import TRACKER "path/to/export.csv"
```

Ask them to save the export into the tracker folder first, never into a website folder. When the import is done and they have checked it, offer to delete the export file; it holds the same private details.

## Where the file comes from

They do the clicking in their own account. Never ask for a password. Menu names move; if a step does not match what they see, ask for a screenshot.

- **Website contact form** (Netlify Forms, Squarespace, Wix, WordPress form plugins, Showit with a form tool, Typeform, Jotform, Google Forms): open the form's submissions or responses page and look for Export or Download CSV.
- **Another client system:** look for an export of leads, contacts or projects as CSV. Export leads and booked clients both if they are separate lists.
- **A spreadsheet:** File, Download, Comma Separated Values (.csv).
- **Just an inbox:** there is nothing to export. Ask them to paste the open inquiries one at a time and use `add`. Ten minutes covers most studios.

## What the script reads

Column names do not need to match exactly. It recognizes the usual ones:

| It fills | From columns named like |
|---|---|
| name, partner | Name, Your Names, Full Name, First Name + Last Name, Partner, Fiance |
| email, phone | Email, Email Address, Phone, Mobile |
| date | Wedding Date, Event Date, Date |
| venue, city | Venue, Location, City |
| guests, budget | Guest Count, Guests, Budget |
| source | How did you hear about us, Source, Referral |
| message | Message, Details, Notes |
| received | Created At, Submitted, Timestamp |
| stage | Status, Stage, Lead Status |
| package, price, paid | Package, Total, Price, Paid, Retainer, Deposit |

"Maya Ortiz & Jon Bell" in one name column is split into the two people. Any column it does not recognize is kept as a note on that client, so nothing is lost.

A status word from another system is matched to the nearest stage (for example "Contacted" becomes replied, "Won" or "Confirmed" becomes booked, "Completed" becomes delivered, "Archived" becomes lost). Rows with no status come in as new inquiries.

## After every import

The script prints what it read. Check it with them before moving on:

1. **Columns read.** If an important column is missing from that line, rename the column header in the file to the plain word (Name, Email, Date, Venue) and import again.
2. **Dates that could not be read.** Fix those with `update <client> --date YYYY-MM-DD` once they tell you the real date. A date written day first (14/03/2027) is read correctly only when the day is above 12; ask if any look swapped.
3. **Old inquiries.** A two-year export will bring in people who are long gone. Run `list TRACKER inquiry` and ask which are still live; mark the rest lost with the reason "old inquiry" so the daily list starts clean.
4. **Booked clients.** Run `list TRACKER booked` and confirm each has the right date, then add package and payments with `money`. This is what makes the date check trustworthy.
