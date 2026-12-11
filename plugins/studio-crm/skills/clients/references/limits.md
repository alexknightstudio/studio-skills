# What this skill does not do

Say these plainly when they come up. A photographer who expects more than this will stop trusting the tracker the first time it lets them down.

- **It does not send email or messages.** It drafts. They send from their own account. Nothing goes out while they are away.
- **It does not collect inquiries.** Nothing arrives by itself. An inquiry is in the tracker only after they paste it, forward it to you in a conversation, or import an export. If they stop feeding it, it goes stale.
- **It does not remind them.** The due list appears when they open Claude and ask. There are no notifications. A habit helps: ask "who's waiting on me?" at the start of each work day.
- **It does not take payments or send invoices.** The money fields are a record of what they tell you.
- **It does not write or send contracts,** and nothing in a draft is legal advice.
- **It does not give clients a login,** a portal, a questionnaire or a gallery.
- **It does not know their calendar.** The date check covers clients in the tracker only.
- **It does not sync.** The tracker is one folder on one computer. A second shooter or studio manager cannot see it unless they share the folder themselves, and two people editing at once will overwrite each other. The optional admin page (below) is a way to look at a snapshot from a phone. It is not a second copy of the tracker and nothing can be changed from it.
- **It does not back itself up.** If the folder is deleted or the computer is lost, the tracker is gone. Tell them to include the folder in whatever backs up their photos, and to keep it out of any public or shared website folder.

## Privacy, in plain words

The tracker is ordinary files in a folder they choose. The script reads and writes only that folder, with one exception they have to ask for: `publish` writes one locked file into their website folder and adds a rule to two of that site's settings files. The script makes no network connections. The locked page goes online only when they publish their site. The client details they paste into a conversation are handled by Claude like anything else they type; that is between them and their Claude account settings. If their clients are in a place with privacy laws that give people the right to see or delete their data, `show`, `export` and `remove` are how they would answer such a request.

## The locked admin page: what it is and is not

`publish` puts a locked copy of the dashboard at `/admin/` on their own website. Be straight about every one of these. If any of them is a problem for the photographer, the answer is to keep the dashboard on their computer.

- **It is only as strong as the passphrase.** The locked file is a public file. Anyone who finds the address can download it and try guesses on their own computer, as fast as they like, forever. Nothing counts wrong tries, nothing locks them out and nobody is told. Six random words from `crm.py passphrase` is far beyond what guessing can reach. A pet's name and a year is not. The script refuses anything under 14 characters, and length alone does not make a passphrase good.
- **A lost passphrase cannot be recovered.** There is no reset and no back door, for them or for anyone. They publish again with a new one.
- **Changing the passphrase does not lock old copies.** If someone saved the locked file while an old passphrase was in use, that saved copy still opens with the old passphrase. So if a passphrase may have got out, treat what that snapshot showed as seen, then publish with a new one.
- **It is a snapshot.** It shows the tracker as of the date on the page. It does not update until they publish it again and put the site online again. Do not let them rely on it for "is this date free?" without checking the date on it.
- **No logins, no roles, no record of visits.** Everyone with the passphrase sees everything on the page. They cannot give an assistant a smaller view, and they cannot see who opened it or when.
- **It is read-only.** Nothing can be added or changed from the page. Changes still happen in the tracker, with Claude.
- **It holds less than the tracker on purpose.** Names, dates, venues, stages, packages, prices and balances. No email addresses, phone numbers, inquiry messages, notes, guest counts, budgets or where an inquiry came from. Those never leave the tracker folder, not even in locked form.
- **What a stranger can tell without the passphrase:** that a locked page made by this tool is there, roughly how big it is (the locked part grows in large steps, so this says little), and when the site was last published. Not who the clients are, how many there are, or any amount.
- **An unlocked page is as private as the device it is on.** The page forgets everything when it is locked, reloaded or closed, and saves nothing in the browser. But while it is open, anyone holding the phone can read it. Use the Lock button.
- **It needs a secure address and a current browser.** The page unlocks only on an address that starts with https (hosts such as Netlify provide that) or when the file is opened on their own computer.
- **Their own promises still apply.** Client names and prices, even locked, are now on a public web server. If their contracts or the privacy law where their clients live says client details stay off public systems, this page is not for them.

For anyone who asks how it is locked: the passphrase is turned into a 256-bit key with PBKDF2-HMAC-SHA256 (600,000 rounds, a fresh random 16-byte salt each time), and the page content is encrypted with AES-256-GCM (a fresh random 12-byte nonce each time). The browser unlocks it with its own built-in cryptography. These are published standards; nothing here is home-made. The encryption code in `scripts/gcm.py` checks itself against the standard's published test cases every time it is used, and `python3 SKILL_DIR/scripts/gcm.py` runs that check on request.

## When it is the wrong tool

Be honest if they describe a studio this does not fit: several people answering inquiries, a team that needs live access from different places with their own logins, clients who need to sign and pay online in one place, or someone who will not open Claude most days. Tell them a hosted client system does those things and this does not.

## If python3 is not available

Check first: `python3 --version`.

- **Mac, and a window asks to install "command line developer tools":** that is Apple's own installer. Tell them to click Install, wait five to ten minutes, then try again.
- **Windows:** try `py --version` and use `py` in place of `python3`. If neither exists, they can install Python from the Microsoft Store (search "Python", publisher Python Software Foundation). Ask before sending them there.
- **They would rather not install anything:** keep the tracker by hand. Make the tracker folder with a `clients` folder in it, and keep one `clients.md` file with a short section per client: names, email, date, venue, stage, whose turn it is, the date of the last message each way, package, paid and balance, then dated notes. Update it yourself each time they tell you something, and work out the due list by reading it. The dashboard, import and export are not available this way. The same rules apply: private folder, never in a website folder, drafts only.
