# Reviewer workflow and automatic requests

## Decisions and scope

- This request supersedes the PRD's customer **Confirm and Submit** requirement. A customer's first authenticated issue message should create a durable, reviewer-visible request without a second click. The AI may collect more details afterward, but it cannot approve or reject.
- A request without a verified order remains an in-progress draft. Once the backend verifies the selected order belongs to the customer and has a meaningful issue description, it creates one tracked case automatically. Missing evidence is shown to the reviewer and blocks approval; the reviewer can request more information or reject.
- The alert is an in-app review-queue update (with polling while the reviewer page is open), not an email or SMS. No external notification provider or credential is required.
- Reviewer is a separate Firebase custom role (`reviewer`). Existing `staff` accounts continue to work during migration. Customers cannot self-assign reviewer permissions. Provision one fictional reviewer through the seed script using a distinct `SEED_REVIEWER_PASSWORD`; do not hardcode credentials or reset production data.
- Uploaded evidence must survive Render restarts. Because Firestore limits a document to 1 MiB and Firebase Storage requires a Blaze plan, store validated uploads in bounded Firestore byte chunks with metadata in `attachments`. Keep read support for older local-file attachments, but new uploads use Firestore. This is a demo-scale solution, not a recommendation for large production media.

## Implementation sequence

1. Add the reviewer role to backend authorization, user profile/seed data, route protection, and the shared sign-in redirect. Reuse the existing staff review APIs and page instead of duplicating the dashboard; present it as a Review page for reviewers.
2. Change the chat flow so the first valid issue produces a case and a timeline event as soon as order ownership and issue details are verified. Use the existing transaction, duplicate lock, and idempotency behavior. Later chat messages and uploads update the same case rather than creating another. Keep incomplete requests visible with clear missing-information indicators.
3. Extend reviewer actions to approve, reject, request details, and add comments. Validate legal transitions and require image evidence and necessary fields before approval. Restrict these actions to staff/reviewer claims on the backend and show only legal controls in the UI.
4. Store new attachment bytes durably in Firestore chunks, retaining type/size/count validation and owner/reviewer-only downloads. Handle partial write failures without reporting success; do not expose storage paths or raw bytes in list APIs.
5. Update the customer UI to show the tracking number and explain that submission is automatic. Keep My Cases and review lists refreshed from Firestore. Update setup docs and environment examples only where configuration changes.
6. Add unit and API integration tests for role isolation, automatic creation, duplicate prevention, incomplete/complete review decisions, comments, and evidence persistence. Run backend tests, lint/type checks, frontend tests/build, and verify the existing deployment configuration is not overwritten.

## Release checks

- Seed the reviewer account with `python seed.py --reviewer-only --confirm-project <project-id>` (without `--reset` on an existing project). The operator supplies `SEED_REVIEWER_PASSWORD` privately.
- Publish backend and frontend only after configuration and tests pass. Existing Render/Firebase deployments are not modified automatically by this plan.
- Verify a real signed-in customer can report an issue, receive a tracking number, refresh My Cases, and that a reviewer sees the case, downloads evidence, requests more information, comments, and decides. Live verification requires the operator's Firebase project and accounts.
