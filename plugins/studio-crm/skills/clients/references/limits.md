# What this skill does not do

Say these plainly when they come up. A photographer who expects more than this will stop trusting the tracker the first time it lets them down.

- **It does not send email or messages.** It drafts. They send from their own account. Nothing goes out while they are away.
- **It does not collect inquiries.** Nothing arrives by itself. An inquiry is in the tracker only after they paste it, forward it to you in a conversation, or import an export. If they stop feeding it, it goes stale.
- **It does not remind them.** The due list appears when they open Claude and ask. There are no notifications. A habit helps: ask "who's waiting on me?" at the start of each work day.
- **It does not take payments or send invoices.** The money fields are a record of what they tell you.
- **It does not write or send contracts,** and nothing in a draft is legal advice.
- **It does not give clients a login,** a portal, a questionnaire or a gallery.
- **It does not know their calendar.** The date check covers clients in the tracker only.
- **It does not sync.** The tracker is one folder on one computer. A second shooter or studio manager cannot see it unless they share the folder themselves, and two people editing at once will overwrite each other.
- **It does not back itself up.** If the folder is deleted or the computer is lost, the tracker is gone. Tell them to include the folder in whatever backs up their photos, and to keep it out of any public or shared website folder.

## Privacy, in plain words

The tracker is ordinary files in a folder they choose. The script reads and writes only that folder and makes no network connections. The client details they paste into a conversation are handled by Claude like anything else they type; that is between them and their Claude account settings. If their clients are in a place with privacy laws that give people the right to see or delete their data, `show`, `export` and `remove` are how they would answer such a request.

## When it is the wrong tool

Be honest if they describe a studio this does not fit: several people answering inquiries, clients who need to sign and pay online in one place, or someone who will not open Claude most days. Tell them a hosted client system does those things and this does not.

## If python3 is not available

Check first: `python3 --version`.

- **Mac, and a window asks to install "command line developer tools":** that is Apple's own installer. Tell them to click Install, wait five to ten minutes, then try again.
- **Windows:** try `py --version` and use `py` in place of `python3`. If neither exists, they can install Python from the Microsoft Store (search "Python", publisher Python Software Foundation). Ask before sending them there.
- **They would rather not install anything:** keep the tracker by hand. Make the tracker folder with a `clients` folder in it, and keep one `clients.md` file with a short section per client: names, email, date, venue, stage, whose turn it is, the date of the last message each way, package, paid and balance, then dated notes. Update it yourself each time they tell you something, and work out the due list by reading it. The dashboard, import and export are not available this way. The same rules apply: private folder, never in a website folder, drafts only.
