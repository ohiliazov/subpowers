# Design index

Copy this file to `.subpowers/design/index.md` when the project has designs, or to
`docs/subpowers/design/index.md` when it keeps them in git. Each page's canvas is the
file `<page>.html` beside it.

- `workflow:` `<a file holding this project's own design process, followed in place of the canvas rounds>`
- `covers:` `<which pages, screens or components the designs define, and at which widths>`
- `primitives:` `<the one table (a Markdown or CSV file) listing every approved primitive by its code file>`
- `icons:` `<the one board holding every approved icon>`

Values are paths, links or short lists, never notes: a board's state and history
belong in the page's decisions file. Designs listed here are binding specs, not
inspiration. The skills read the relevant part before touching anything it
covers, build it as drawn (structure, styles, copy, order), and ask before any
deviation. `subpowers-design` reads the rest when it draws: one canvas per page,
the primitives table and the icons board looked at first, and every approval
Locked in the page's decisions file. A `workflow:` file replaces those canvas rounds with the
project's own process; delete the bullet to keep them.
