# If python3 is not available

Check first: `python3 --version`.

- **Mac, and a window pops up asking to install "command line developer tools":** that is Apple's own installer and it is safe. Tell them: "Your Mac wants to install a small Apple toolkit that includes Python. Click Install and give it five to ten minutes. It's a one-time thing." Wait, then try again.
- **Windows:** try `py --version` and use `py` in place of `python3`. If neither exists, they can install Python from the Microsoft Store (search "Python", publisher Python Software Foundation). Ask before sending them there.
- **They would rather not install anything:** carry on by hand, as below. Slower, same result.

## Doing the scripts' jobs by hand

| Script | By hand |
|---|---|
| `studio.py init` | Copy everything in `SKILL_DIR/template/site/` to `site/`. Copy `SKILL_DIR/template/CLAUDE.md`, `netlify.toml` and `gitignore` (as `.gitignore`) to the folder root. Make `originals/` and `.studio/`. Write `.studio/state.json` as `{"version": 1, "done": []}`. Never overwrite an existing file. |
| `studio.py done <phase>` | Add the phase name to `done` in `.studio/state.json`. |
| `studio.py save` | `git add -A && git commit -m "<message>"` if git exists; otherwise copy `site/` to `.studio/backups/<date-time>/`. |
| `studio.py apply-profile` | In every `.html` file under `site/`, replace `Studio Name`, `[City]`, `[City, State]`, `[Region]`, `hello@yourdomain.com`, `www.yourdomain.com`, `yourhandle` and `[Your name]` with the profile values. Skip any value that is empty. |
| `studio.py contrast` | Aim for dark text on light backgrounds at a ratio of 4.5 to 1 or better; when unsure, go darker. |
| `photos.py prep` | Mac: `sips -s format jpeg -s formatOptions 80 -Z 2400 in.jpg --out site/images/hero/out.jpg` (1600 for folders other than hero) and a 1000px copy into `.studio/previews/`. Windows: ask them to export from Lightroom at 2400px and 1600px, quality 80. |
| `photos.py names` | Rename each web-size file to its `name` from `.studio/photos.json`. |
| `check.py` | Search `site/` for `[`, `Studio Name`, `yourdomain`, `yourhandle` and `placeholders/`. Open every page and click every link. Confirm every `<img>` has real `alt` text and no photo is over 900 KB. |
| `studio.py init --rebuild` | As `init`, but copy `SKILL_DIR/template/base/` to `site/` and `template/CLAUDE-rebuild.md` as `CLAUDE.md`, and write `"path": "rebuild"` into `state.json`. |
| `capture.py site` | Open each page of their site in a browser tool and save its text to `.studio/capture/<page>/text.md`; note the menu, fonts and colors in `.studio/capture/summary.md`. |
| `capture.py images` | Ask for fresh exports instead. |
| `old_urls.py` | Open `<their site>/sitemap.xml` in the browser and copy the list. |
