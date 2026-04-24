# Zhangqiu Taobao Comment OCR Design

## Goal

Build a first-pass OCR pipeline for the 2026-04-23 Zhangqiu Taobao manual comment screenshots. The pipeline should convert each visible, valid comment into one structured row while preserving OCR evidence and excluded samples for review.

This OCR stage is scoped to the current visible comments in the existing screenshot batch only. It does not attempt to collect all comments for each product and does not modify the existing Taobao listings or comment-target pipelines.

## Scope

This design covers:

- Reading `page_type == comment` screenshots from the existing manual screenshot session.
- Running full-image OCR on each comment screenshot.
- Grouping OCR blocks into comment candidates.
- Emitting one row per visible valid comment.
- Excluding obviously invalid or non-comment content into a separate reviewable table.
- Linking each comment row back to its paired detail screenshot and copying the paired detail title and shop name.

This design does not cover:

- Additional screenshot capture.
- Full-product comment crawling.
- Sentiment analysis, topic coding, or downstream research labels.
- Writing into existing Taobao `comments/` pipeline tables.

## Source Data

Source session:

```text
data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/01_raw/sessions/20260423_taobao_search_filtered_recapture/
```

The screenshot manifest already contains paired rows like:

```text
01_detail_01.jpg
01_comment_01.jpg
```

The stable join key across detail and comment outputs is:

```text
source_session_id + sample_group
```

Where:

- `source_session_id` is `20260423_taobao_search_filtered_recapture`
- `sample_group` is `01` through `40`

## Output Location

Comment OCR outputs live in a new sibling directory:

```text
data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/comments/20260423_taobao_search_filtered_recapture/
```

The pipeline writes:

```text
ocr_text_by_screenshot.csv
taobao_comment_raw_ocr.csv
taobao_comment_exclusion_sample.csv
metadata.json
screens/<sample_group>/ocr.txt
```

This keeps comment OCR outputs separate from:

- `manual_screenshots/02_ocr/detail_top/`
- `data/brands/zhangqiu_dacong/pipelines/taobao/listings/`
- `data/brands/zhangqiu_dacong/pipelines/taobao/comments/`

## Architecture

The pipeline should reuse the same broad pattern as the detail-top OCR implementation:

1. Read the manifest and keep only `page_type == comment`.
2. Run RapidOCR on the full screenshot.
3. Normalize OCR output into sortable text blocks with geometry.
4. Persist all OCR blocks for audit.
5. Filter obvious UI noise and invalid review text.
6. Group remaining blocks into comment candidates using vertical layout and metadata cues.
7. Parse each candidate into structured fields.
8. Write valid comments to the main output and excluded candidates to the exclusion output.
9. Backfill paired detail title and paired detail shop name by joining on `source_session_id + sample_group`.

The OCR stage must prefer traceability over aggressive normalization. Every parsed comment row should remain explainable through `comment_source_text`, per-screen OCR text files, and block-level OCR records.

## File Structure

Planned files:

```text
scripts/taobao/06_extract_comments_from_screenshots_ocr_core.py
scripts/taobao/06_extract_comments_from_screenshots_ocr.py
tests/taobao/test_comment_ocr.py
tests/taobao/test_comment_ocr_cli.py
```

Responsibilities:

- `06_extract_comments_from_screenshots_ocr_core.py`
  - OCR block normalization
  - comment manifest filtering
  - candidate grouping
  - field extraction
  - exclusion classification
  - CSV and metadata writing

- `06_extract_comments_from_screenshots_ocr.py`
  - CLI argument parsing
  - OCR engine creation
  - session loading
  - batch execution

- `test_comment_ocr.py`
  - pure-function tests with hand-written OCR blocks

- `test_comment_ocr_cli.py`
  - CLI tests with mocked OCR engine

## Evidence Output

### `ocr_text_by_screenshot.csv`

The block-level evidence table should keep the same geometry schema used by detail OCR:

```text
source_session_id,sample_group,page_type,capture_index,block_index,text,confidence,bounds,left,top,right,bottom,center_x,center_y,screenshot_path
```

### `screens/<sample_group>/ocr.txt`

Each screenshot should also have a plain-text OCR dump written in top-to-bottom order for quick inspection.

## Main Output Schema

### `taobao_comment_raw_ocr.csv`

Each row is one visible valid comment:

```text
brand_slug
brand_name
platform
source_session_id
sample_group
comment_screenshot_file
detail_screenshot_file
screenshot_path
ocr_path
comment_id
comment_index
detail_title_text
detail_shop_name
raw_rating_text
raw_comment_text
raw_user_text
raw_user_vip_text
raw_user_level_text
raw_purchase_quantity_text
raw_comment_time_text
raw_sku_text
raw_repurchase_text
raw_comment_tag_text
raw_image_marker_text
raw_followup_text
raw_followup_time_text
raw_like_count_text
raw_seller_reply_text
raw_extra_metadata_text
comment_source_text
has_88vip
has_image
has_followup
has_seller_reply
is_repurchase
like_count_value
parse_confidence
is_truncated
truncation_position
layout_warning
parser_version
notes
```

Field guidance:

- `detail_title_text` and `detail_shop_name` are copied from the paired detail OCR output.
- `detail_screenshot_file` should usually be `<sample_group>_detail_01.jpg`.
- `comment_id` should be deterministic and unique within the batch, for example based on `brand_slug`, `sample_group`, and `comment_index`.
- `raw_user_level_text` is the OCR text for the user-level or identity marker shown to the right of the username.
- `raw_purchase_quantity_text` stores purchase quantity text if visible.
- `raw_repurchase_text` stores explicit repurchase wording.
- `raw_comment_tag_text` stores visible platform review tags when present.
- `raw_extra_metadata_text` stores extra comment-adjacent text that cannot be confidently mapped to another field.
- `like_count_value` is a parsed integer only when the OCR text is unambiguous; otherwise leave it empty and preserve only `raw_like_count_text`.

## Exclusion Output

### `taobao_comment_exclusion_sample.csv`

Each row is an excluded candidate or excluded text fragment:

```text
brand_slug
brand_name
platform
source_session_id
sample_group
comment_screenshot_file
screenshot_path
candidate_index
excluded_text
exclude_reason
source_text
parser_version
notes
```

This table exists so invalid or filtered-out content can still be audited.

## Comment Grouping Rules

The grouping phase should operate on OCR blocks sorted by:

```text
top, left, block_index
```

Grouping logic should rely on a combination of:

- Vertical proximity
- Known comment metadata markers
- Known reply/follow-up markers
- The difference between short metadata blocks and longer body text blocks

Candidate grouping assumptions:

- A comment candidate may contain username, VIP text, level text, rating text, body, time, SKU, image indicator, repurchase wording, follow-up text, likes, and seller reply.
- Some fields may be absent even for valid comments.
- Topmost and bottommost visible comments may be truncated.

The grouping logic should be conservative. If two adjacent comment bodies cannot be reliably separated, the candidate should stay low-confidence rather than being forced into a high-confidence structured row.

## Confidence and Truncation

Every output row should include quality markers.

### `parse_confidence`

Allowed values:

```text
high
medium
low
```

Rules:

- `high`: A reasonably complete body plus at least one supporting metadata field such as user, time, or SKU.
- `medium`: A complete-looking body with weaker metadata support.
- `low`: A likely comment with missing structure, strong OCR corruption, or obvious partial capture.

### `is_truncated`

Allowed values:

```text
0
1
```

### `truncation_position`

Allowed values:

```text
none
top
bottom
```

Rows with cropped top or bottom content should remain in the main output if they still contain useful comment body text, but they must be marked low-confidence and truncated.

## Layout Warnings

`layout_warning` should be empty when nothing suspicious is detected. Otherwise it may contain values such as:

```text
possible_stitch_gap
large_vertical_gap
bottom_cutoff
top_cutoff
```

This field is intended for screenshot-layout problems such as long-image stitching errors or abrupt block gaps that make grouping less trustworthy.

## Invalid Comment Exclusion Rules

The first-pass exclusion rules should remove obvious non-analytic content while keeping borderline valid text reviewable.

Planned exclusion reasons:

```text
default_positive_review
too_short_generic
navigation_or_filter_text
shop_or_product_noise
duplicate_stitch_fragment
truncated_without_body
no_comment_body
```

Interpretation:

- `default_positive_review`: System-generated positive review with no meaningful user text.
- `too_short_generic`: Minimal generic text with no analytical value.
- `navigation_or_filter_text`: Sorting, filtering, tabs, buttons, and navigation.
- `shop_or_product_noise`: Product title remnants, recommendation text, or shop UI noise.
- `duplicate_stitch_fragment`: Duplicate fragments introduced by long-image stitching overlap.
- `truncated_without_body`: A cropped fragment that lacks usable comment body text.
- `no_comment_body`: Candidate contains metadata but no usable review body.

Important distinction:

- A short but meaningful review such as a concise freshness or quantity observation should stay in the main table.
- A partial comment with useful body text should stay in the main table but be marked low-confidence.

## Field Extraction Rules

First-pass extraction should prefer raw OCR text over aggressive normalization.

Specific field expectations:

- `raw_rating_text`: values such as `超赞`, `一般`, `糟糕`
- `raw_user_vip_text`: values such as `88VIP`
- `raw_user_level_text`: user status or level text to the right of the username
- `raw_purchase_quantity_text`: phrases describing purchase count
- `raw_comment_time_text`: visible review timestamp
- `raw_sku_text`: purchased variant or specification text
- `raw_repurchase_text`: explicit repurchase statements
- `raw_image_marker_text`: visible image marker text indicating pictures are attached
- `raw_followup_text`: visible follow-up review text
- `raw_followup_time_text`: timestamp associated with follow-up review
- `raw_like_count_text`: visible like count text
- `raw_seller_reply_text`: merchant reply text if present

Boolean and parsed helpers:

- `has_88vip = 1` when `raw_user_vip_text` clearly indicates 88VIP, else `0`
- `has_image = 1` when the candidate visibly indicates attached pictures, else `0`
- `has_followup = 1` when follow-up text is present, else `0`
- `has_seller_reply = 1` when seller reply text is present, else `0`
- `is_repurchase = 1` when repurchase wording is confidently detected, else `0`
- `like_count_value` should only be filled when a reliable integer can be parsed

## Linking to Detail OCR

The comment OCR pipeline must enrich each comment row from the paired detail OCR output located under:

```text
data/brands/zhangqiu_dacong/pipelines/taobao/manual_screenshots/02_ocr/detail_top/20260423_taobao_search_filtered_recapture/taobao_detail_top_raw_ocr.csv
```

Join rule:

```text
source_session_id + sample_group
```

Fields copied from detail OCR:

```text
detail_title_text
detail_shop_name
detail_screenshot_file
```

The pipeline should not copy detail price text into the comment table.

## CLI Behavior

The comment OCR CLI should mirror the detail OCR CLI structure.

Expected arguments:

```text
--session-root
--output-dir
--min-confidence
--max-images
--overwrite
```

Behavior:

- Read source metadata and screenshot manifest from the provided session root.
- Keep only comment screenshots.
- Build the default output directory under `manual_screenshots/02_ocr/comments/`.
- Run OCR and print per-screenshot progress.
- Support small probe runs through `--max-images`.
- Refuse to write into an existing output directory unless `--overwrite` is given.

## Testing Strategy

Tests should avoid running real OCR in unit tests.

Core tests should cover:

- OCR block normalization
- comment-manifest filtering
- grouping multiple comments in one screenshot
- field extraction for rating, username, 88VIP, user level, purchase quantity, time, SKU, repurchase text, image markers, follow-up, likes, and seller reply
- exclusion of default positive reviews and UI noise
- truncation handling
- layout warning handling
- detail-row backfill by `source_session_id + sample_group`
- output writing for main table, exclusion table, block evidence, and metadata

CLI tests should cover:

- default output directory calculation
- mocked OCR execution for a small comment screenshot batch
- `--max-images`
- existing output directory refusal

## Risks and First-Pass Limits

Known risks:

- Long stitched screenshots may duplicate or split comments.
- OCR corruption may damage rating labels, VIP badges, or numeric counts.
- Top and bottom comments may be partially visible only.
- Username, SKU, and time blocks may appear on separate lines and not always maintain stable order.

First-pass behavior should favor:

- Preserving evidence
- Conservative grouping
- Low-confidence marking instead of overfitting
- Separate exclusion output instead of silent drops

## Success Criteria

The first implementation is successful when:

- All 40 comment screenshots can be OCR-processed from the existing session.
- The pipeline emits a block-level evidence table, one-row-per-valid-comment table, exclusion table, metadata, and per-screen OCR text files.
- Comment rows are linked to their paired detail screenshot by `source_session_id + sample_group`.
- `detail_title_text` and `detail_shop_name` are backfilled onto comment rows.
- Invalid review patterns are excluded into a separate table with explicit `exclude_reason`.
- The code is covered by pure-function tests and mocked CLI tests.
