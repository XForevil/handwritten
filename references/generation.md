# Generation routes and manual return

## Choose and check an available route

Use an authorized native image tool first, or an existing user-configured provider
that satisfies the job. Follow the user's preference when they have selected a
route. Do not replace an explicit manual preference with an automatic call.

Before sending personal sources or making a paid/external call, check the actual
tool's capabilities and the host's permissions. Use existing authorization within
its scope. Do not invent a permission requirement for routine already-authorized
work, and do not treat this skill as permission to bypass a host restriction.

A user-configured route needs the following actionable minimum:

| Item | What must be established |
| --- | --- |
| Invocation | Existing named tool, available HTTP client using the documented provider protocol, or user-configured adapter path and input/output contract. |
| Model | Accessible model/deployment ID and support for reference-guided image generation/editing. |
| References | Supported image count, order and upload mechanism; enough capacity for the required handwriting references and any context. |
| Output | Retrievable original image bytes/files, supported PNG/transparency or clean white background, and adequate resolution. |
| Authentication | Credentials handled by the tool, client, adapter or a user-configured secret mechanism; no key in prompts, profiles or logs. |
| Limits | Size/format limits, cost authorization where applicable, return/error behavior and available usage limits. |

Use `examples/generation-profile.example.json` to record non-secret configuration.
Inspect documentation or metadata, check tool/client/adapter availability, and validate that
required inputs can be passed before making generation calls. If documentation is
insufficient, report the exact missing capability; a live probe is itself a real
call and must fall within authorization. Never claim a dry check proved visual quality.

For direct HTTP, establish the endpoint, authentication mechanism, model, reference
image encoding/upload method, actual request fields, response image retrieval
and error behavior from the provider's documentation or the user's working example.
Use the available HTTP client within host permissions; keep secret values out of
visible command arguments and logs. A separate adapter is optional when the client
can already follow that protocol.

Do not assume different services share an endpoint, SDK or request schema. Do not
install a provider package or adapter implicitly. Resolve missing details from
available documentation, ask for the exact missing invocation contract, or offer
the manual route when an automatic route cannot be used.

A single-reference provider cannot silently drop additional necessary references.
Use a reviewed labeled reference sheet if supported and adequate, choose another
available route, or hand off manually. Reassess clarity after combining references.
Avoid including the original worksheet when an isolated ink block does not need it;
if included as context, state that it must not be recreated in the output.

## Tailor the prompt to the writer

For both automatic and manual generation, start with the user's own writing.
Keep explicit style requests distinct from what the samples show.

1. **Choose examples for the answer.** For prose, use a readable crop of
   consecutive lines so joins, word spacing and line rhythm remain visible.
   For short answers, look for the actual letters or numerals. For formulas,
   include examples of how the writer places indices and draws fractions.
   Keep useful neighboring strokes. Exclude unrelated print, names and IDs.
2. **Find recurring features.** Compare repeated forms within and across samples.
   Describe what stays recognizable and what varies, such as where strokes join
   or taper, which letters extend below the line, and how spacing changes in a
   dense passage. Check the orientation before interpreting slant. Ignore camera
   skew, blur and isolated slips. If headings and working notes differ, use the
   style relevant to the requested block.
3. **Give each image a role.** Prefer separate, legible crops when supported.
   Identify the primary example and refer to other crops by attachment order.
   If one image suffices, use it alone. When a character or symbol appears in
   both the sample and the answer, describe how the writer forms it. For
   instance, “in image 2 the 7 starts with a short bar and its diagonal extends
   below the other digits” tells the renderer which details to preserve.
   After approval, an accepted ink block can help keep later pages consistent.
   Keep the original handwriting as the point of comparison to catch drift.
4. **Describe how to continue the writing.** Ask for the verified text as if
   the writer continued the primary example. Resist tidying up the observed
   variation in size, slant and spacing. Avoid forcing identical heights
   or fixed spacing where the samples vary. If the writing is upright, even and
   unjoined, preserve that. Avoid random wobble, invented joins and mistakes.
   Keep the answer area, required line breaks and meaningful notation intact.

### Example style instructions

Use only cues supported by the current samples or requested by the user.
Keep them outside the text to be rendered. These examples describe different
writers.

> Continue the working notes in image 1. In 得 the last vertical stroke extends
> well below the rest of the character. Keep the quick joins within characters
> and the uneven gaps between them. Follow image 2 for the short, slightly
> rising fraction bars. Keep indices distinct.

> Follow the upright, separate letters in image 1. Keep the small round dot on
> each i and the open top of the 4. Repeated letters stay close in height.
> Leave a clear gap between words, as in the last line.

## Render verified answer blocks

Use the already checked transcript. Give each block a stable ID linked to its page
and question. Specify exact line breaks where layout requires them, desired aspect
ratio, usable pixel size, margins and transparent or clean white background.
Supply handwriting references in declared order and distinguish them from context.

Require handwriting-only output with no worksheet recreation, extra headings, watermark,
frame, invented text or unrelated marks. Preserve accents, punctuation, units,
superscripts/subscripts, fraction structure and figure relationships. Do not ask the
generator to solve or improve the verified answer while drawing it.

Keep titles and headings that belong to the verified answer. Prefer coherent
generated lines or blocks; do not silently substitute printed fonts or mix
unrelated glyph styles when generation fails. A local character repair may reuse
accepted handwritten strokes after checking neighboring letters, accents and indices.

Keep the raw returned donor. Read all content, check the margins around strokes
and reject clipped or unreadable text. Compare recurring forms and their spacing
with the chosen crops, then check again at the final writing size. If the text is
correct but looks generic, identify the specific discrepancy before a local retry.
For example, if separate letters have become joined, supply a clearer word crop
and specify where the pen lifts. Composition and pixel auditing remain separate
checks. Follow the placement reference.

Read the returned file's actual dimensions; a requested canvas size is not proof
of the returned size. An ink-only donor may have a different size or aspect ratio
if it remains complete and sufficiently clear. Measure its actual crop coordinates
and preserve ink aspect ratio when placing it. Keep the original worksheet size
fixed; do not stretch the donor or resize the worksheet to compensate.

Track initial attempt and retries per block. Default to at most two local retries;
the user may change this budget. Retry only defective blocks with a specific fix.
Stop at the limit or repeated uncorrected failure, retain good artifacts, explain
the defect and identify what is needed next. Do not switch providers indefinitely.

## Manual handoff when automatic generation is unavailable or chosen

Explain the actual gap or acknowledge the user's chosen route, then provide a
self-contained task for each block or clearly indexed batch. Give exact attachments
by filename/ID, role and upload order; never say merely "use the previous images."
Persist the transcript, placement decisions, approvals and pending IDs before waiting.

Adapt this complete prompt, replacing every bracketed value before delivery:

> Create one handwriting-only answer image for block [BLOCK_ID], associated with
> worksheet [PAGE_ID], question [QUESTION_ID]. Attachments in upload order:
> 1. [REFERENCE_FILENAME/ID]: handwriting reference, [features to match].
> 2. [NEXT_REFERENCE_FILENAME/ID]: handwriting reference, [features to match].
> [List every attachment actually supplied; include worksheet/context only if needed
> and identify it explicitly as context, never the requested output.]
> Continue the handwriting in [PRIMARY REFERENCE] using only the answer below.
> [Point to a letter, character or symbol in a named attachment and describe
> its distinctive shape or stroke. Use a form from the answer when available.
> Describe the observed variation and any requested changes.]
> Keep the answer legible. Render exactly the following verified answer in
> [LANGUAGE], keeping the indicated line breaks and all meaningful symbols:
> [COMPLETE VERIFIED TRANSCRIPT; explicit figure instructions/labels if required].
> Do not solve, paraphrase, omit, add or correct this text. Preserve units,
> punctuation, superscripts, subscripts and the stated figure relationships.
> Output only the answer ink on [TRANSPARENT/CLEAN WHITE] background, as a PNG of
> [WIDTH] by [HEIGHT] pixels (or [APPROVED MINIMUM/ASPECT] if the service has fixed
> sizes). Leave [MARGIN] around all strokes; no clipping. No worksheet, printed
> questions, border, watermark, decorative text or unrelated marks. Keep ink
> [COLOR/STYLE]. The image will be composited into [TARGET_ASPECT/SPACE_DESCRIPTION].

Remove unused attachment entries and add all actual references. Include a separate
return instruction alongside the prompt:

> Download the original/full-resolution generated PNG using the service's download
> control. Return it here as [BLOCK_ID].png and include block ID [BLOCK_ID]. Do not
> return a screenshot, a chat preview, a recompressed image or a link requiring a
> different account. For a batch, return one image per listed ID without renaming
> IDs. If the service cannot meet the requested format, size or content, report the
> limitation rather than presenting an unsuitable file as complete.

On return, verify the ID, source job version, file type, dimensions, background,
content and margins; preserve the original donor and record defects. Continue with
local placement and review, then sample approval if not already covered. Returned
images are candidates, not accepted final pages. Keep the same retry counts and
prior approvals across manual handoffs and automatic/manual route changes.
