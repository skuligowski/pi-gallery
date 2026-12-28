# Browse pages

## Goal

Let the family open the gallery in a browser, pick a drive and walk through its directories, on a phone or a laptop. This is the second half of browsing and uses the [Browse API](browse-api.md). It shows names only; thumbnails and opening photos are separate features.

## What to implement

**Start page, `/`**

- Lists all drives by name. Choosing one opens its root directory.
- An unavailable drive is greyed out, marked "Unavailable" and cannot be opened.
- The connection status stays at the bottom of the page.

**Directory page, `/library/{directoryId}`**

- Shows the path at the top, for example `Drives / Sample Photos / 2024 / 07 Summer`. Every part except the last is a link; `Drives` leads to the start page.
- Lists the subdirectories first, as links, and then the photos and videos. Files show their name and whether they are a photo or a video. They cannot be opened yet.
- An empty directory says "No photos or videos here".
- The browser tab shows the directory's name.

**On both pages**

- Names are sorted by the browser's language, and numbers by value, so `2` comes before `10`.
- A click opens the next page at once. The path stays at the top, already showing the new directory, with "Loading…" below it until the data is there. When an address is opened directly, the path shows only `Drives` until then.
- If a directory cannot be opened, the page says "This directory is not available" and links to the start page. The message is the same for every `4xx`.
- If the server does not answer or fails, the page says "Cannot reach the gallery" and has a "Try again" button.

Back, Forward, refresh and copied links work, because every directory has its own address. Any other address shows "Page not found" with a link to the start page.

## Guidelines

- Add one dependency: `react-router` version 8, for addresses, links and the Back button. It is MIT licensed and works with our React version.
- React Router 8 needs Node 22.22 or later. CI and the Docker image already use a recent Node 22. Raise `engines` in `frontend/package.json` to match, and update Node on the development Mac, which has 22.14.
- Use its "data" mode, `createBrowserRouter`, but no router `loader`: a loader would hold the click until the data is there. Each page loads its own data through one shared hook, `useLoader`, which cancels the old request and ignores its answer when the user has already moved on.
- Turn on `ScrollRestoration`, so a newly opened page starts at the top. Returning to the old scroll position after Back is not included, because the list is not there yet when the page opens.
- Do not use its "framework" mode, which adds a Vite plugin and server rendering.
- Call the API only through `src/api/client.ts`, with the generated types. It contains plain functions without React. They throw a `BusinessError` for a `4xx`, which the page handles, and a `SystemError` when the server fails or cannot be reached, which every page shows the same way.
- Sort with the browser's built-in `Intl.Collator` and its `numeric` option.
- Use real links, not click handlers, so opening in a new tab and copying a link work.
- Design for a phone first: rows large enough to tap, and long names and paths wrap instead of scrolling sideways. Use LESS CSS Modules and no UI component library; choose one when the thumbnail grid or viewer needs it.
- Layout: one column of full-width rows, each at least 44 px high. On a laptop, the column is centred with a maximum width.
- The path wraps onto more lines and scrolls away with the page.
- Subdirectories have a simple folder icon, drawn as inline SVG. Files have the text label "Photo" or "Video".
- Keep the current light colours and system font, and add one accent colour for links. The visual design of the grid and Viewer, including dark mode, is decided with those features.
- No backend or API change. Web already returns the UI for `/library/...` addresses.
- Add routing to the stack in [architecture.md](../architecture.md) and remove it from the open choices there.

## Done when

- A browser test starts at `/`, opens `Sample Photos`, `2024` and `07 Summer`, and sees `beach.jpg`. Back returns to `2024`, the path leads up again, and opening the copied address directly shows the same directory.
- An unavailable drive is shown as unavailable and is not a link.
- Subdirectories come before files, and `2` comes before `10`.
- The path shows all parents in order and links to each of them.
- A `404`, a server that cannot be reached and an empty directory each show their own message. "Try again" loads the page once the server is back.
- An unknown address shows "Page not found".
- At a phone's width, a long directory name does not make the page scroll sideways.
- Existing checks pass, including the start page's connection status tests. Update the row in [features.md](../features.md) with the delivered behavior and PR.
