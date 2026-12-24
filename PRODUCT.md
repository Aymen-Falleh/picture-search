# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack
Vite, React 19, TypeScript, Tailwind 4, React Three Fiber, `motion`. Approved by the owner on 2026-12-23.

## Users
One person, at their own laptop, looking for a picture they remember among up to 2,000 of their own. They know what is in it or who is in it, not where the file is or when it was taken.

## Product Purpose
Finds personal pictures from a description, a name, a face, an example picture, or words printed in the picture. Success: the picture they had in mind comes forward within one search.

## Positioning
Everything, including face recognition, runs on the owner's laptop and works with the network off. It is free and needs no account.

## Operating Context
Pictures stay in the owner's folder, which the app can read but never change. Indexing runs in the background, can be paused, and resumes after a stop. Sessions are short: open, ask, look, follow similar pictures.

## Capabilities and Constraints
- Search by words, by names (together, any, only), by example picture, or by printed text.
- Strong matches and "might also fit" are separate. When nothing fits, the app says so and offers the closest pictures.
- Faces and pets are grouped automatically; the owner names, corrects, merges or deletes them.
- Results show real evidence only: recognized names, matched printed text, similarity. No generated descriptions.
- 5.7 GB of RAM and integrated graphics; the 3D view must hold 45 fps with 2,000 pictures or reduce detail.
- English only. No date filter in this version.

## Brand Commitments
The owner chose "cinematic, dark, immersive", with pictures floating in depth and flying forward when they match. Name, logo, colors and fonts: none given, so undecided. The working name is "Picture search".

## Evidence on Hand
- 287 openly licensed test pictures with credits (`testset/manifest.json`); the astronauts in them stand in for friends in the demo.
- Measured results in `docs/model-trial.md` and `docs/search-quality.md`.
- There are no users, reviews or testimonials to cite.

## Product Principles
1. The pictures are the interface; controls stay out of their way.
2. Say what matched and why, and admit when nothing did.
3. Every guess the app makes can be corrected in place.
4. Movement explains what the search did.

## Accessibility & Inclusion
Full keyboard use. A flat grid is the default with reduced motion or without WebGL. WCAG 2.1 AA contrast.
