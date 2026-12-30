# Roadmap

Planned future capabilities for Rumzhi. None of the items below are implemented yet.

## Environment (Open Multi-Character Scene)

*Status: Note only — not built.*

- An open, unguided scene featuring **several characters**, each represented as a **separate agent**.
- **No tasks or goals** — free-form conversational immersion rather than goal-directed roleplay.
- Conducted in the **user's chosen target language**.
- Language **level chosen by the user and overridable** at any time.
- **English subtitles** displayed alongside the target-language dialogue.
- Uses **one coordinating call per turn** to stay within free-tier model rate limits.
- Requires **more than three distinct voices** (expanding beyond the current voice assignment pool).

## Additional Future Directions

- Additional language/exam profiles activated in `backend/content/catalog.json` using the single-source profile and `ProfileScorer` interface.
- `profile_id` migration on `mistakes` for per-exam mistake bank isolation when users actively practise multiple exams.
- Community peer-practice features (placeholder route `/community` currently shows Coming soon).
