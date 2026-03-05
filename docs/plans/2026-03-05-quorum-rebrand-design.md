# Quorum: Brand & Engagement Design

**Date:** 2026-03-05
**Status:** Approved

## 1. Name & Positioning

**Name:** Quorum (replacing "Lector")
**Sub-name:** Collective Research Intelligence
**Tagline:** "Stay current, together"

### Why Quorum

- **Literal:** A quorum requires people — inherently collaborative
- **Scientific:** Quorum sensing (microbiology) — organisms coordinating through signals. Lab members signal important papers to each other
- **Academic:** Evokes scholarly governance, peer review — familiar without being stuffy
- **Phonetic:** Two syllables, starts with uncommon letter (Q), easy to say in any language, impossible to misspell

### Why not Lector

- Conflicts with existing open-source ebook reader (GitHub, Wikipedia page)
- Conflicts with Waldorf Lector vocoder plugin, VIAVI 7310 Lector software
- "Lector" = "reader" in Spanish/Portuguese — zero distinctiveness
- Doesn't convey collaboration (core identity)
- Hannibal Lecter association

### Naming hierarchy

- **App name:** Quorum
- **Collaborative spaces:** Labs (keep existing term)
- **Personal feed:** Your Feed

## 2. Visual Identity

### Logo Mark

**Primary mark:** Bold geometric Q where the tail is formed by three small dots converging inward — representing researchers signaling to each other (quorum sensing). The dots flow into the Q's counter, suggesting knowledge flowing into a collective.

**Simplified mark:** Q letterform with dot-tail — usable as favicon and app icon.

**Wordmark:** "Quorum" set in Newsreader (display serif), with the Q given extra presence (slightly larger or bolder). Use italic variant for brand moments.

### Color Palette

| Token | Light Theme | Dark Theme | Usage |
|-------|-------------|------------|-------|
| Primary | `#c2410c` (burnt orange) | `#ea580c` | Personal feed, primary actions, brand |
| Primary hover | `#9a3412` | `#f97316` | Hover/active states |
| Accent | `#0d9488` (teal) | `#14b8a6` | Labs, collaboration, social features |
| Accent hover | `#0f766e` | `#2dd4bf` | Lab hover/active states |
| Background | `#f8f6f2` (warm paper) | `#141414` | Page background |
| Surface | `#ffffff` | `#1e1e1e` | Cards, panels |

**Visual language:** Orange = personal feed. Teal = collaborative/lab features. This gives Labs their own visual identity within the app.

### Typography

Keep existing pairing — already strong:

- **Display:** Newsreader (serif) — headings, brand, titles
- **Body:** DM Sans (sans-serif) — UI, body text, labels
- **Refinement:** Use Newsreader italic for wordmark and key brand moments

### Favicon

Replace Vite default (`/vite.svg`) with custom Q mark — geometric Q with three-dot tail, primary orange on transparent background.

## 3. Psychological Design Principles

### 3a. Social Proof & Reciprocity

**Lab activity indicators on papers.** When a paper in your feed has been interacted with by lab members, show a subtle signal:

- "2 in your lab read this" — small teal text beneath paper card
- "Starred by Dr. Chen" — when a labmate starred a paper you haven't read

**Implementation:** Query `UserPaperState` entries for users sharing labs with the current user. Display as one-line annotation on paper cards. No new models needed.

### 3b. Progress & Completion Drive

**Positive framing of unread counts:**
- Show "12 new today" instead of "47 unread"
- "All caught up!" reward state (already implemented)

**Reading streak (lightweight):**
- Small indicator in sidebar or header: "5-day streak"
- User opened app and read at least one paper each day
- No gamification overkill — quiet acknowledgment

### 3c. Variable Reward & Curiosity

**"New since last visit" divider:**
- When returning after absence, highlight papers published since last session
- Subtle divider: "3 new since yesterday"
- Creates anticipation on each return (variable ratio reinforcement)

### 3d. Loss Aversion (gentle)

**Weekly digest concept (future):**
- Email summarizing lab activity: what was read, recommended, and what you might have missed
- Framed as "This week in your lab" — positive, not stressful
- Not part of initial implementation

## 4. Social Engagement Features

Ordered by impact-to-effort ratio.

### 4a. Paper Reactions (within Labs)

Quick-reaction buttons on papers in lab context. Purpose-built academic signals:

| Reaction | Meaning | Icon |
|----------|---------|------|
| Relevant | "This relates to our work" | Target/bullseye |
| Discuss | "Let's talk about this" | Speech bubble |
| Methods | "Interesting methodology" | Flask/beaker |
| Skeptical | "I have concerns" | Question mark |

Appear as small tappable chips below paper cards in lab feeds. Aggregated display: "Relevant (3) - Discuss (1)".

**Data model:** New `LabPaperReaction` table: lab_id, paper_id, user_id, reaction_type, created_at.

### 4b. Lab Activity Feed

Subtle activity stream in lab view — not a separate tab, but a header summary or sidebar panel:

- "Dr. Chen starred 3 papers today"
- "Alex recommended a paper 2h ago"
- "New: 8 papers from your shared feeds this week"

**Implementation:** New API endpoint aggregating recent `UserPaperState` changes and `LabRecommendation` entries for lab members. No new models.

### 4c. "Trending in Your Labs" on Home Feed

Small section at top of home feed: papers that multiple lab members interacted with (starred, reacted, recommended) in the past week.

- Maximum 3-4 papers
- Compact horizontal row
- Bridges personal reading and lab collaboration

### 4d. Reading Insights (Lab-level)

Simple insights card in lab view showing collective stats:

- "Your lab read 34 papers this week"
- "Most active: Dr. Chen (12 papers)"
- "Top source: Nature Methods"

### Explicitly not implementing

- Public profiles / researcher discovery — changes product nature
- Comments / discussion threads — high complexity, low initial value vs. reactions
- Notifications system — premature; weekly digest is enough
- Cross-lab paper sharing — labs are private spaces

## 5. Rename Scope

All references to "Lector" or "ScholarFeed" must be updated:

| Location | Current | New |
|----------|---------|-----|
| `frontend/index.html` title | Lector | Quorum |
| `frontend/src/components/Sidebar.tsx` | Lector | Quorum |
| `frontend/src/pages/LoginPage.tsx` brand title | Lector | Quorum |
| `frontend/src/pages/LoginPage.tsx` tagline | Research reading, refined. | Collective Research Intelligence |
| `frontend/src/index.css` brand icon | "L" | "Q" |
| `backend/app/main.py` FastAPI title | ScholarFeed | Quorum |
| `backend/pyproject.toml` name | scholar-feed | quorum |
| `README.md` | ScholarFeed | Quorum |
| `backend/app/services/feeds.py` User-Agent | Lector/1.0 | Quorum/1.0 |
| localStorage theme key | lector-theme | quorum-theme |
| OPML export filename | lector-subscriptions.opml | quorum-subscriptions.opml |
