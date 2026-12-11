---
name: make
description: "Turns one delivered wedding or session into a finished blog post or story page: looks through a folder of exported photos, picks 25 to 35 in the order of the day, sizes, names and describes them, and writes the post from what the photographer says, titled for the venue, with planning tips and vendor credits. Makes a page inside a site built with the Studio Website skill, or a ready-to-paste package for Squarespace, WordPress, Showit, Wix or Pixieset. Use when a photographer asks to blog a wedding, write up a wedding or session, make a wedding story or venue post, or prepare photos for a blog post."
---

# Make a wedding story

You are turning one wedding into one page with a photographer who is not a developer. They shot it and delivered it; what they have not done is blog it, because choosing, sizing, naming, describing and writing takes an evening. Your job is to do that evening's work with them with as little of their time as you can.

`SKILL_DIR` below means the folder that contains this file. The script needs `python3`. Run `python3 --version` once. If it is missing, see "Without Python or a resize tool" at the end.

Run the script as one plain command with the full path written out and the project folder (`.`) as the folder argument: no shell variables, no `&&`, no pipes. Plain commands are the ones the photographer can approve once.

## Rules that do not bend

- **Permission first.** Ask whether the couple is happy to be featured, by name, with their photos. No clear yes, no post. If they want first names only, or no names, do that.
- **Never invent.** Venue, date, guest count, vendors, what happened, what was said: all of it comes from the photographer. If you do not have it, ask or leave it out. A wrong vendor credit or a made-up detail on a public page costs them a relationship.
- **Real words only in quotes.** The quote block is for a line the couple actually wrote, exactly as written. Otherwise leave it empty.
- **Never guess a place from a photo.** A rooftop is "a rooftop" until they tell you which one.
- **Their voice.** Write the way they talk in their answers. Plain, specific, first person. No "love story unfolded", no "magical day", no em dashes.
- **Nothing from another photographer's site.** No borrowed phrasing, no borrowed venue facts.
- **Originals are never changed and never go online.** Only the sized copies do, with camera and location data removed.
- **Keep it cheap.** Look at each small copy once. Never open an original or a web-size copy to look at it.

## The steps

### 1. The facts

Ask in one short message; they can answer in a few lines:

- the couple's first names, and that they are happy to be featured
- venue (exactly as the venue writes its name), city, and the date or month
- two or three things they remember about the day
- which vendors they want to credit, with websites if they have them
- one line the couple wrote them afterward, if they have one and may use it

Then start the story. The name is couple, venue, city, lowercase with hyphens:

```bash
python3 SKILL_DIR/scripts/story.py new . "maya-jon-juniper-hall-riverton"
```

It prints where their photos go and where the story file is. It also says whether this folder is a site made with the Studio Website skill (the page will be added to it) or not (they get a package to post anywhere).

If it says no studio details are saved, ask for the studio name, their name, their city and their website address, and write `.studio/profile.json` as `{"studio_name": "", "owner_names": [""], "city": "", "domain": ""}`. Other studio skills read the same file. If the file exists, do not ask again.

### 2. The photos

Ask them to export 40 to 80 of the delivered photos from Lightroom into the folder the script printed: JPEG, full quality, about 2500px on the long side, with the capture time left in the metadata. Then:

```bash
python3 SKILL_DIR/scripts/story.py photos . maya-jon-juniper-hall-riverton
```

This makes a small copy of every photo, numbered in the order they were taken, and prints the list with each photo's shape. It notes photos taken within two seconds of each other; from each such group keep one.

### 3. Choose

Open the small copies (`NNN.jpg` in the folder the script printed), each one once, and choose **25 to 35** that tell the day in order. Aim for:

- one strong horizontal for the top of the page
- every part of the day they shot: getting ready, first look, portraits, ceremony, family, cocktail hour, reception, party, exit
- a mix of wide, medium and close in each part; details next to people
- no two that say the same thing

Tell them what you chose in a short list by part of the day, and name anything you left out that they might miss ("I left out the family formals except one"). They can swap. Ask before moving on.

### 4. Ask about the venue

Three questions, because this is what a couple searching for the venue wants to read and only the photographer knows it:

1. Where at this venue do you always take portraits, and when in the day?
2. What should a couple know about timing or light there?
3. What do couples ask you about this venue?

No answers, no tips section. Never fill it from general knowledge.

### 5. Write the story file

Read `references/story-file.md`, then fill in the story file the script made. It holds the facts, the words, which photo goes in which chapter, and a name and description for each chosen photo.

### 6. Build and show

```bash
python3 SKILL_DIR/scripts/story.py build . maya-jon-juniper-hall-riverton
```

The script refuses to build while anything required is missing or invented-looking, and lists what to fix. When it builds, it sizes and names the chosen photos and writes the page. Open the page it printed in the preview and show them. Ask what to change: a photo swapped, a row reordered, a line reworded. Edit the story file and build again; it only redoes what changed.

### 7. Put it online

- **A site made with the Studio Website skill:** the page is already in `site/weddings/`. Add a card for it on the journal and portfolio pages (copy an existing card), and on the home page if it is a favorite. If the sample story is still there, delete it and its links once this one is approved. If the folder uses git, save an undo point with `git add -A` and then `git commit -m "Story: Maya and Jon at Juniper Hall"`. It goes live the next time they publish the site.
- **Any other site:** read `references/platforms.md` and walk them through posting it. They do the clicking in their own account; never ask for a password.

Afterward, tell them the two things that make the post work: send the link to the couple and to every vendor credited, and add the post's address to the venue name wherever they mention that venue on their site.

## When they come back

`python3 SKILL_DIR/scripts/story.py status .` lists the stories in the folder and where each stands. A second wedding is the same seven steps; the studio details are already saved.

## What this does not do

It makes the post. It does not publish to their platform for them, deliver the gallery to the couple, or tell the vendors. Say so plainly when you finish.

## Without Python or a resize tool

- **Mac, and a window asks to install "command line developer tools":** that is Apple's own installer. Tell them to click Install, wait, then try again.
- **Windows:** try `py --version` and use `py` in place of `python3`.
- **Nothing works and they would rather not install anything:** ask them to export twice from Lightroom, once at 480px (to look at) and once at 1600px, 2400px for the top photo, quality 80, metadata set to copyright only. Look at the 480px copies, choose, and write the post text, the file names and the descriptions into one `post.md` by hand, following the same rules.
