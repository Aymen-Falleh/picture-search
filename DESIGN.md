---
name: Picture search
description: Your picture library as a dark stage, where a search is a lighting cue.
colors:
  house: "oklch(0.17 0.065 286)"
  wing: "oklch(0.225 0.08 286)"
  rail: "oklch(0.42 0.1 286)"
  edge: "oklch(0.6 0.09 286)"
  tungsten: "oklch(0.95 0.035 85)"
  dim: "oklch(0.79 0.045 290)"
  alarm: "oklch(0.78 0.14 30)"
  gel-0: "oklch(0.82 0.16 75)"
  gel-1: "oklch(0.73 0.18 5)"
  gel-2: "oklch(0.76 0.12 205)"
  gel-3: "oklch(0.81 0.17 135)"
  gel-4: "oklch(0.76 0.13 305)"
  gel-5: "oklch(0.71 0.18 38)"
  gel-6: "oklch(0.91 0.15 102)"
  gel-7: "oklch(0.74 0.12 245)"
typography:
  display:
    fontFamily: "Sofia Sans Extra Condensed Variable, Arial Narrow, sans-serif"
    fontSize: "4.5rem"
    fontWeight: 750
    lineHeight: 1
  display-small:
    fontFamily: "Sofia Sans Extra Condensed Variable, Arial Narrow, sans-serif"
    fontSize: "3rem"
    fontWeight: 750
    lineHeight: 1
  script-line:
    fontFamily: "Sofia Sans Extra Condensed Variable, Arial Narrow, sans-serif"
    fontSize: "3.4rem"
    fontWeight: 700
    lineHeight: 1.25
  script-line-small:
    fontFamily: "Sofia Sans Extra Condensed Variable, Arial Narrow, sans-serif"
    fontSize: "2.1rem"
    fontWeight: 700
    lineHeight: 1.25
  headline:
    fontFamily: "Sofia Sans Extra Condensed Variable, Arial Narrow, sans-serif"
    fontSize: "1.875rem"
    fontWeight: 750
    lineHeight: 1.2
  title:
    fontFamily: "Sofia Sans Extra Condensed Variable, Arial Narrow, sans-serif"
    fontSize: "1.5rem"
    fontWeight: 750
    lineHeight: 1.333
  lead:
    fontFamily: "Sofia Sans Variable, system-ui, sans-serif"
    fontSize: "1.125rem"
    fontWeight: 400
    lineHeight: 1.556
  body:
    fontFamily: "Sofia Sans Variable, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.45
  label:
    fontFamily: "Sofia Sans Variable, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 600
    lineHeight: 1.45
rounded:
  none: "0"
spacing:
  row-gap: "6px"
  stage-gap: "8px"
  xs: "0.5rem"
  sm: "0.75rem"
  md: "1rem"
  lg: "1.5rem"
  gutter: "2rem"
components:
  button:
    textColor: "{colors.tungsten}"
    typography: "{typography.label}"
    rounded: "{rounded.none}"
    padding: "0.35rem 0.95rem"
    height: "2.6rem"
  button-active:
    backgroundColor: "{colors.rail}"
  button-lit:
    backgroundColor: "{colors.tungsten}"
    textColor: "{colors.house}"
    typography: "{typography.label}"
    rounded: "{rounded.none}"
    padding: "0.35rem 0.95rem"
    height: "2.6rem"
  button-lit-hover:
    backgroundColor: "white"
  button-lit-active:
    backgroundColor: "{colors.dim}"
  button-forget:
    textColor: "{colors.alarm}"
    rounded: "{rounded.none}"
    padding: "0.35rem 0.95rem"
  field:
    backgroundColor: "{colors.house}"
    textColor: "{colors.tungsten}"
    rounded: "{rounded.none}"
    padding: "0.35rem 0.75rem"
    height: "2.6rem"
  search-line:
    textColor: "{colors.tungsten}"
    typography: "{typography.script-line}"
    rounded: "{rounded.none}"
  gel-amber:
    backgroundColor: "oklch(0.35 0.09 75)"
    textColor: "{colors.tungsten}"
    rounded: "{rounded.none}"
    padding: "0.2rem 1.6rem 0.2rem 0.2rem"
    height: "2.9rem"
  gel-amber-hover:
    backgroundColor: "oklch(0.43 0.11 75)"
  gel-amber-lit:
    backgroundColor: "{colors.gel-0}"
    textColor: "{colors.house}"
  nav-link:
    textColor: "{colors.dim}"
    typography: "{typography.label}"
    padding: "0.75rem 0"
  nav-link-current:
    textColor: "{colors.tungsten}"
  photo-panel:
    backgroundColor: "{colors.wing}"
    width: "24rem"
---

# Design System: Picture search

## Overview

**Creative North Star: "The Dark Stage"**

The library is a dark stage and a search is a lighting cue. Pictures hang at many depths in blue-violet darkness. When the owner says what they remember, the room goes down, the matches light up and travel forward, and everything else stays behind them in the dark. State is shown by light first and by words second.

The pictures are the interface. Controls are flat, square and few: one large sentence field low on the screen, a row of colored gels for the people and pets who have names, three words of navigation. Color is information, not decoration. Warm tungsten white marks what can be used and what has focus; a saturated color always means one named person or pet.

The working pages (People & pets, Library, the panel beside an opened picture) use the same darkness, lettering and controls without the depth. They are plain ruled lists, not cards.

**Key Characteristics:**
- Blue-violet darkness everywhere, never neutral black.
- Pictures are lit or dimmed, and never recolored.
- One stored color per named person or pet, from a set of eight.
- Condensed theatre-bill lettering for names, answers and the search sentence.
- Square corners, thin lines, no box shadows, no glass.
- Movement only explains what a search or an opening did.

## Colors

One hue of darkness, one warm white, and eight saturated gels that are reserved for people and pets.

### Primary
- **Tungsten** (`tungsten`): text, the primary button, the line under the search field, the current page's underline, the caret, text selection, progress, and every focus outline. It is the only "usable" color. An unnamed face is also outlined in it.

### Secondary: the gels
Each named person or pet has one of eight colors, stored with the name as a number from 0 to 7 and kept for as long as the name exists. A new name gets the color that the fewest names have, so two names share one only when all eight are taken.

- **Amber** (`gel-0`), **Rose** (`gel-1`), **Peacock** (`gel-2`), **Leaf** (`gel-3`), **Lavender** (`gel-4`), **Ember** (`gel-5`), **Straw** (`gel-6`), **Steel blue** (`gel-7`).

The same color follows the name everywhere: its swatch by the search field, its beam on the stage, the 4px line under its portrait in People & pets, the small square beside it in an opened picture, and the outline around its face. An unlit swatch keeps the hue at low lightness (`oklch(from var(--gel) 0.35 0.09 h)`) under tungsten text; a lit one uses the full color under house-colored text.

### Neutral
- **House** (`house`): the page, the stage, the opened picture's surround, field interiors, and text on any bright surface. Dimmed pictures on the stage fade toward it.
- **Wing** (`wing`): the one raised tone. The panel beside an opened picture, and the placeholder behind images still loading.
- **Rail** (`rail`): list rules, link underlines at rest, a pressed button, the empty part of a progress bar. It is too dark for text or for the border of a control.
- **Edge** (`edge`): the 1px border of buttons and fields.
- **Dim** (`dim`): secondary text, field labels, placeholders, inactive navigation, and field borders on hover.
- **Alarm** (`alarm`): error text, and the confirming button that forgets a person. Nothing else.

### Named Rules
**The Gels Belong to People Rule.** A gel color means one named person or pet. Never use one for a button, a status, a category, a chart or decoration.

**The Tungsten Works Rule.** Controls and focus are tungsten. No second accent is added for "primary" or "active".

**The Untinted Picture Rule.** A picture's brightness may change; its color may not. Beams go behind lit pictures, never over them.

## Typography

**Display Font:** Sofia Sans Extra Condensed Variable (with Arial Narrow)
**Body Font:** Sofia Sans Variable (with system-ui)

**Character:** One family at two widths. The extra-condensed cut reads like a theatre bill and lets long names and answers stand very large; the normal width does all the quiet work. Both are bundled with the app, so nothing is fetched from the network.

The root size is 106.25% (17px), so 1rem is 17px throughout.

### Hierarchy
- **Display** (750, 4.5rem, 1; 3rem below 640px): the page's one answer or title, such as "26 pictures match" or "People & pets". Balanced wrapping.
- **Script line** (700, 3.4rem, 1.25; 2.1rem below 640px): the search field. It is typed at display size, like a line of script.
- **Headline** (750, 1.875rem, 1.2): sections of a page, and names in the People & pets list (at 700). "Who are they?" is one step larger at 2.25rem, as is the pair of names shown while two gels are held together.
- **Title** (750, 1.5rem, 1.333): sections in the opened picture's panel, and "These might also fit" on the stage.
- **Lead** (400, 1.125rem, 1.556): the sentence under a display title, limited to about 60ch.
- **Body** (400, 1rem, 1.45): everything else.
- **Label** (600, 1rem): buttons and navigation. Gel names are slightly heavier (650). Field labels are regular weight in dim.

Counts that change or line up use tabular figures.

### Named Rules
**The Bill Rule.** Condensed lettering is for names, answers, headings and the search sentence. Buttons, labels, explanations and navigation stay at normal width.

**The Sentence Case Rule.** Everything is in sentence case, with no letter-spacing and no small label above a heading.

## Layout

**The stage** fills the window behind everything. Pictures sit on a loose grid, 1.62 by 1.3 units per place, each shifted a little and set at a depth between +1.4 and -5.1 units; deeper ones are darker, from full light down to 0.32. The camera has a 42 degree field of view and rests 9 units from the front. Before a search, dragging moves through the library, the wheel goes deeper toward the pointer, and a click opens. Moving the pointer leans the view slightly, so depth shows while the front stays put.

**During a search** up to 24 matches stand in tidy, uncropped rows between the title and the search bar, 8px apart and as large as that area allows (at most 440px tall). Certain matches come first and take up to 70% of the height; up to 16 possible ones follow under "These might also fit", at no more than 80% of the smallest certain match. When nothing fits, the closest pictures are shown half-lit and at most 170px tall. "See all N in the grid" appears when some are not shown, and applies to that search only.

**The bars.** Navigation sticks to the top. The search bar is fixed to the bottom: gels in a row, then the search line with its buttons at its end. Gutters are 2rem, or 1rem below 640px. On the stage the bars have no edge (see Elevation & Depth); elsewhere they are plain house color.

**The grid** is the flat alternative: justified rows with a 6px gap, 13rem tall (7.5rem on small screens), each picture at its own proportions within 0.5 to 2.6. Without a search the pictures rest at 66% opacity and light up under the pointer or focus. The grid is the default with reduced motion, at 640px and below, and without WebGL. "Show grid" and "Show space" switch and the choice is remembered. If the stage fails to load or loses its graphics context, the grid takes over.

**Working pages** are one column, up to 72rem wide, with lists up to 48rem and text up to about 60ch. Lists are separated by 1px rail lines. Sections are far apart (2.5 to 3.5rem) and their contents close (0.25 to 1rem).

**The opened picture** covers the window: the picture centered at up to 88dvh and never above its real width, with a 24rem panel on the right that scrolls by itself. Below 1024px the panel moves underneath and the whole view scrolls.

**Small screens** (below 640px): gels become one horizontally scrolling row with lit names first, the search line takes a full row above its buttons, "Search by picture" shortens to "By picture", and Clear becomes an icon with a spoken label.

## Elevation & Depth

There are no box shadows. On the stage, depth is real: position, size and light. Everywhere else there are two flat tones, house and wing, and thin lines.

Bars over the stage use shades: the dark behind the words thins out into the pictures. The top shade is house at 90%, fading out 3rem below the navigation. The bottom one starts 5rem above the search bar and ends in solid house. During a search the navigation and result title share one even shade at 86%, with a short fade under the title only, so the navigation never dims the title.

### Named Rules
**The Light Is Depth Rule.** Bring something forward by lighting it and dimming the rest, not by a shadow, a blur or a border.

**The No Edge Rule.** Over pictures, a bar fades out. It never ends in a line, a translucent blurred panel or a box.

## Shapes

Every corner is square: pictures, portraits, buttons, fields, swatches, panels. Borders are 1px on controls and 2px under the current page and the search line; the search line thickens to 5px on focus. Icons are drawn as 1.75px strokes with square ends and take the text's color.

The one round shape is the hole punched through the top right corner of a gel, 0.2rem in radius. It is a real cutout that shows what is behind it. It identifies a gel, so nothing else has one.

## Components

### Buttons
Flat and plain, 2.6rem tall (44px); beside the search line they grow to 3.5rem from 640px up.
- **Default:** transparent with an edge border. The border turns tungsten on hover; the background turns rail when pressed.
- **Lit:** solid tungsten with house text; white on hover, dim when pressed. One per view, for the main action: Find, Find similar pictures, Start.
- **Forget:** default shape in alarm, shown only as the second step of a confirmation, beside "Keep".
- **Disabled:** 50% opacity. While working, the label says so ("Looking", "Saving", "Pausing").
- **Text button:** underlined in rail, which becomes the text color on hover. For small corrections and secondary choices, such as "Not a cat" or "Show grid".

State changes take 0.15s.

### Gels
A flat sheet of color, 2.9rem tall, holding a 2.5rem portrait and the name. It is a toggle button.
- **Unlit:** the gel's hue, dark. **Hover:** a little lighter. **Lit:** full color, house text.
- **Dragged** (mouse or trackpad only): full color, tilted 2 degrees, blended as light (`screen`) so two overlapping gels mix. It springs back when released.
- **Held over another:** both names disappear from the swatches and are written large above the row as "A and B", while their two beams preview on the stage. Dropping searches for both, together with anyone already lit.
- **Focus:** the outline sits inside the swatch, 4px in, because the cutout would clip it outside. On a lit gel it is house-colored.

Names the app reads in a typed sentence light up as gels, so a wrong guess can be switched off. With anyone lit, "Show pictures with" offers All of them, Any of them, or Only them.

### Fields
House background, edge border, 2.6rem tall, with a dim label above. The border turns dim on hover. Focus uses the standard outline. Errors are alarm text below the field.

**The search line** has no box, only a 2px tungsten line under the text. Focus thickens that line by 3px and replaces the outline. An example picture appears as a 3.5rem square before it.

### Navigation
Three words in dim, tungsten on hover. The current page is tungsten with a 2px underline. Indexing progress appears as plain text on the right (hidden on small screens); a lost connection appears there in alarm, at every size.

### Result title
A large answer, then one line saying what was asked, how many pictures were looked at and how long it took. The answers are "N pictures match", "Nothing certain" and "No good match". Changes are announced politely to screen readers.

### Picture tiles
A picture and nothing else: no caption, frame or badge. On the stage a hovered or focused picture brightens to full light and comes slightly forward. In the grid the focus outline sits 3px inside.

### Opened picture
The panel holds, in order: previous, next and Close; Find similar pictures; Why it matched; In this picture; Text in the picture; File. Reasons state only real evidence: a recognized name, matched printed text, how close it ranked. Pointing at or focusing a face in the list outlines it on the picture (2px, in its gel color). Every guess has its correction beside it.

### Lists and progress
Rows between rail lines. A named person's row is a portrait with a 4px gel line, the name in condensed lettering, a count, and "Edit", which opens in place. Indexing steps show a count each; the running one is heavier and has a thin, flat progress bar, tungsten on rail.

### Motion
One curve is used for interface movement: `cubic-bezier(0.16, 1, 0.3, 1)`, a quick start with a long settle.

- **The cue.** All lights that go down start at once and finish in 260ms, while pictures that do not match sink 6 units back. Matches start 90ms after the cue, each 14ms behind a better one (at most 180ms more), and travel for 700ms, brightening as they come. The whole cue ends within 970ms. Certain matches reach full light, possible and closest ones 0.4, the rest 0.05, or 0.012 in a search for people because beams need a dark room.
- **Beams.** One soft-edged beam per lit person, from above, added together as light where they cross. For two or more they fan out and cross at the middle of the matches. In a search they stand 1.2 units behind the front plane, just behind the matches, at power 0.5. Without a search, as when previewing a pair, they stand behind the whole library at 0.85. They fade in and out smoothly. The grid has no beams; there the lit gels carry the meaning.
- **Opening a picture.** It moves and grows from its place on the page in 480ms, while the stage darkens over 300ms and the panel fades in over 350ms after 80ms. **Closing** is a plain 160ms fade.
- **"These might also fit"** fades in after 600ms, when its pictures have arrived.
- **Clearing a search** sends every picture home and returns the camera to where the owner left it.
- **Reduced motion.** The grid is the default. If the owner still chooses the space, cues, camera and beams jump to their end state, the pointer no longer leans the view, and an opened picture appears in place. CSS transitions and animations take no visible time.
- **Under load,** the stage lowers its resolution when frames average over 22ms. It draws only while something changes.

### Keyboard
- **Focus** is always a 3px tungsten outline, 3px outside, or inside where it would be clipped. It must be visible against pictures.
- **`/`** selects the search line from anywhere on the Pictures page except inside a field or an opened picture. **Enter** searches.
- **Each set of pictures is one tab stop.** Arrow keys move between pictures by their position on screen; Home and End go to the first and last. Enter opens.
- **The stage without a search** is also one tab stop. It starts from the picture nearest the middle, and arrows walk to the nearest picture in that direction while the camera follows. Enter opens.
- **Gels** are toggle buttons, so lighting two of them does the same as dragging one onto the other.
- **An opened picture** is a modal dialog. Left and Right change picture (not while typing), Escape closes, and focus returns to where it was. Back also closes it, however many pictures were viewed.

## Do's and Don'ts

### Do:
- **Do** use `house` for every background and `wing` only for the opened picture's panel and image placeholders.
- **Do** read a person's color from their stored number, and show it everywhere their name has a mark.
- **Do** put a name next to every gel color, so color is never the only sign.
- **Do** dim what does not match and keep it in place, so the library is visibly still there.
- **Do** give every drag or pointer action a button or key that does the same.
- **Do** keep a cue under one second, and give every new movement a still version.
- **Do** say plainly when nothing fits, and show the closest pictures half-lit.
- **Do** keep pictures at their own proportions, limited to 0.5 to 2.6 in rows.

### Don't:
- **Don't** use a gel color for anything but a named person or pet, or assign colors by list position.
- **Don't** tint, filter or lay color over a lit picture.
- **Don't** use neutral black or gray; the darkness is blue-violet.
- **Don't** round corners, or put pictures or people in cards.
- **Don't** use box shadows, blurred glass, or glowing outlines. The search line's focus is a hard line, not a glow.
- **Don't** put captions, scores or badges on pictures; reasons belong in the opened picture.
- **Don't** set buttons, labels or explanations in the condensed lettering.
- **Don't** use `rail` for text or control borders; it is for rules and underlines.
- **Don't** add movement that does not explain a search, an opening or a pointer action.
- **Don't** remove a focus outline without an equally clear replacement.
