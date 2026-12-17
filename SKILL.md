---
name: handwritten
description: Solve and verify written homework, generate answers matching supplied handwriting references, and place reviewed ink onto the original worksheet pages. Use for creating completed worksheet images across subjects, with automatic image generation or a manual generation handoff.
disable-model-invocation: true
---

# Handwritten

Turn complete worksheet sources and handwriting references into reviewed completed
pages. Preserve the worksheet as the final canvas and treat generated handwriting
as fallible content that must be checked before delivery.

Communicate in the user's language. Keep instructions, labels and answer language
consistent with the assignment and the user's preferences.

## Read only the guidance needed now

- For source sufficiency, scope, conflicting information and sample approval, read
  [intake-and-approval.md](references/intake-and-approval.md).
- Before selecting or invoking a generator, or preparing a manual return task, read
  [generation.md](references/generation.md).
- Before placing ink, creating masks, auditing or packaging pages, read
  [placement-and-qa.md](references/placement-and-qa.md).
- If an input has multiple frames, an unexpected decoded format, or an EXIF
  orientation issue, read [source-images.md](references/source-images.md).

The local helper is optional: `scripts/page_tools.py` uses Python 3.10+ and Pillow 9.1+.
Its commands are `compose CONFIG`, `audit CONFIG`, and `pack CONFIG ARCHIVE`.
See the placement reference and `examples/placement.example.json` for its schema.
Other local image tools are suitable if they enforce the same pixel invariants.
Image-generation capability alone does not imply composition or audit capability.

## Required workflow

### 1. Establish the job

Inventory the original page files, page order, requested questions, handwriting
references, relevant context, expected answer depth, and available capabilities.
Use existing conversation decisions and job records before asking for information.
Keep a resumable job record in a user-authorized working location, separate from
the portable skill and final page package.

Reference sufficiency depends on clarity and coverage. Three to six clear images
are a useful starting recommendation, not a mandatory count. Check the actual
letters, numerals, formulas, punctuation and diagrams needed for this job.
Request specific missing material when its absence prevents reliable work.

Require complete original pages and enough context to identify the questions.
Check the decoded image format, frame count and orientation before measuring
regions. A file named `.jpg` may contain multiple frames. Resolve the intended
page/frame explicitly and verify any normalized PNG against it; never silently
discard other frames. Use the source-image guidance when this occurs.
Do not invent missing pages, reconstruct cropped questions, guess illegible
symbols, or assume that unprovided pages do not exist. Continue independent
inventory or solvable sections while dependent work waits for missing inputs.

### 2. Solve and verify the content

Transcribe questions accurately enough to resolve ambiguity, then solve before
generating handwriting. Adjust reasoning depth to the subject, task and user.
Check answers independently where practical, including units, signs, conditions,
citations or evidence when relevant. Resolve source conflicts explicitly.

Do not apply a mathematics-only template to other subjects. Review prose for
meaning and factual accuracy, language tasks for the requested construction,
and figures for labels, relationships and conventions. Formulas, diagrams and
chemical structures convey meaning and need substantive checking.

Keep a verified answer transcript indexed by page and block ID. The generator
renders that transcript; it does not become the authority for solving the task.

### 3. Choose a generation route and tailor the handwriting prompt

Prefer available native image tools or a user-configured provider that can accept
the required references and return retrievable images. Check capabilities and
existing authorization before sending materials. Follow host permissions and
the user's tool, privacy and image-generation preferences.

A configured provider needs a usable tool, an available HTTP client with the
provider's documented request/response contract, or a user-configured adapter.
A provider name or API key alone is insufficient. Do not assume shared APIs,
embed credentials in this skill, implicitly install adapters, or bypass tool restrictions.
Use [generation.md](references/generation.md) for the minimum configuration.

If automatic generation is unavailable, fails without a reliable automatic
alternative, or the user chooses manual generation, provide the complete manual
handoff and resume from returned images. Explain the capability gap precisely.

Before generating ink or handing off a prompt, inspect the writer's samples and
turn recurring features into specific prompt instructions for each type of answer.
Use [generation.md](references/generation.md) to select crops and describe the
writer's natural variation. Keep the verified text and layout constraints separate
from the handwriting cues.

### 4. Produce and approve a representative sample

Choose a page representing the actual handwriting, density, symbols and layout.
Generate its answer blocks and compose them onto the original. Compare the
writing at its placed size with the original references, then check content
and placement. Show a complete page plus readable detail crops.
Identify any provisional or failed check instead of calling it a final sample.

Obtain explicit approval of the sample before batch production. Reuse recorded
approval when it covers the same handwriting, placement and answer style; do not
request it again merely because work resumed or a different agent continues it.
A material change outside that approval needs a new focused confirmation.

### 5. Compose without altering the source

By default, generate answer-only ink blocks and composite them locally onto
immutable source images. Do not ask a generator to recreate the full worksheet
and assume the questions will remain intact.

Use the EXIF-oriented RGB source as the pixel baseline. Final lossless PNG pages
must have exactly the same dimensions and preserve all pixels outside reviewed
allowed regions and inside protected regions. Preserve original files separately.

Review writable regions manually. Protect printed questions, existing handwriting,
rules, diagrams and faint or colored marks with boxes or masks as needed.
Foreground detection is a conservative aid, not reliable layout understanding.
Reject ink conflicts; do not erase existing content or clip strokes to conceal them.

Keep target question positions fixed and preserve ink aspect ratios. If space is
short, improve wrapping or concise wording without sacrificing required content.
Do not shrink to unreadability, move questions, or silently add a continuation
page. Obtain an agreed layout alternative when the original space is inadequate.

### 6. Review, retry locally, and deliver

Re-read the actual rendered words, numerals, units, equations, superscripts,
subscripts and diagram labels against the verified transcript. Check handwriting
consistency, legibility, natural spacing, page placement and each figure's meaning.

Retry a defective block locally, retaining good blocks and approved decisions.
Default to at most two local retries per block, adjustable by the user. Stop when
that budget is exhausted or the same defect persists without a credible fix;
state the failure and the decision needed before further generation.

Audit final image dimensions and actual pixel changes with the local helper or
equivalent tooling. Pixel checks do not establish answer correctness or handwriting
quality, and visual approval does not replace pixel checks.

Deliver the reviewed page PNGs in known order and, when requested, an audited
archive. Label incomplete pages honestly. Keep personal reference images, source
worksheets, prompts, credentials and job records out of the final page archive.
Report what was checked and any remaining limits without claiming unperformed
model, content or image-processing validation.
