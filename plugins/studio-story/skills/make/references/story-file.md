# The story file

`story.json` is the whole story in one place. Fill it in, run `build`, and the script makes the page. Leave a value as `""` or `[]` when you do not have it; never fill a gap with a guess. Do not add keys.

```json
{
  "kind": "Real wedding",
  "couple": "Maya and Jon",
  "ok_to_feature": true,
  "venue": "Juniper Hall",
  "venue_url": "https://...",
  "city": "Riverton",
  "region": "New York",
  "date_line": "Married June 14, 2026",
  "title": "Juniper Hall wedding in Riverton: Maya and Jon",
  "seo_title": "Juniper Hall Wedding, Riverton | Studio Name",
  "description": "Maya and Jon's June wedding at Juniper Hall in Riverton: a greenhouse ceremony, dinner in the courtyard and a rooftop first look.",
  "excerpt": "A greenhouse ceremony and a courtyard dinner under string lights.",
  "hero": {"n": 31, "name": "couple-in-juniper-hall-courtyard-at-dusk", "alt": "A bride and groom stand under string lights in a brick courtyard at dusk."},
  "intro": ["First paragraph.", "Second paragraph."],
  "quote": {"text": "", "who": ""},
  "chapters": [
    {
      "heading": "Getting ready at the Alder Inn",
      "text": ["A sentence or two."],
      "photos": [
        {"n": 3, "name": "bride-reading-a-letter-by-the-window", "alt": "A bride in a robe reads a handwritten letter beside a tall window."},
        {"n": 7, "name": "wedding-dress-hanging-in-the-inn-window", "alt": "A wedding dress hangs in a hotel window above the street.", "full": true}
      ]
    }
  ],
  "tips": [{"lead": "Do portraits before the ceremony.", "text": "The courtyard is in shade by five."}],
  "vendors": [{"role": "Planner", "name": "Name", "url": "https://..."}],
  "closing": {"heading": "", "text": "Two sentences, ending with [Ask about your date](../contact.html)."},
  "faq": [{"q": "Is there a rain plan at Juniper Hall?", "a": "Yes: ..."}],
  "film_embed": "",
  "contact_url": "",
  "back_url": "",
  "page_url": ""
}
```

## The facts

- `ok_to_feature`: `true` only after the photographer says the couple agreed. The script will not build without it.
- `kind`: the small label above the title. "Real wedding", "Engagement session", "Elopement".
- `venue`: exactly as the venue writes it. `city` is the venue's city, which may not be the studio's.
- `date_line`: the line under the title, written as it should read: "Married June 14, 2026", "June 2026". Empty if they would rather not say.

## The words

- `title`: venue first, then city, then the couple. This is what a couple searching the venue sees.
- `seo_title`: under 60 characters, venue and city, then the studio. `description`: one sentence a couple would click, 70 to 160 characters, naming venue and city.
- `intro`: two short paragraphs. The first carries the facts people search for: names, venue, city, season, and one or two specifics they told you. The second is why the day stuck with the photographer, in their words.
- `chapters`: four to seven, in the order of the day. A heading that names the place when you know it ("Getting ready at the Alder Inn", "The ceremony in the greenhouse") and one to three sentences from what they told you. A chapter with nothing to say can have one plain sentence; do not pad.
- `tips`, `faq`: only from their answers about the venue. `lead` is the tip in a few words; it is shown in bold.
- `closing`: speaks to the next couple planning a wedding at this venue.
- `quote`: the couple's own words, exactly, and who said them. Empty otherwise.
- Any text can hold a link written as `[words](address)`. No other formatting.

## The photos

Each chosen photo is `{"n": number, "name": "...", "alt": "..."}`, using the numbers from the `photos` list.

- `name` becomes the file name: what is happening, then the place when you know it. Lowercase, hyphens, no dates or camera numbers: `first-look-on-the-rooftop-juniper-hall`. Every name different.
- `alt`: one plain sentence for someone who cannot see the photo: "A groom wipes his eyes as his bride walks down the aisle." No "photo of", no keywords, no guest names.
- `hero` is the top photo: horizontal, and it reads at a glance. It can also appear in a chapter under a different name.
- The script lays the photos out in rows of two to four in the order you list them. Add `"full": true` to a horizontal photo to give it a row of its own; use it once or twice in a story, on the strongest wides.
- Order within a chapter is the order on the page. Start a chapter with a wide, end on a moment.

## Only when the folder is not a Studio Website site

- `contact_url`: their contact page, for the button at the end.
- `back_url`: their blog or portfolio page, for a "More stories" button. Optional.
- `page_url`: the full address this post will live at, if they will host the page as it is. Leave empty when they will paste it into a blog editor.

`film_embed` is the embed address Vimeo or YouTube gives for the couple's film (it starts with `https://`), or empty.
