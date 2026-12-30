# Aldera Cloud Operations Associate (ACO-A): exam guide

Version 2.1, effective October 2026

- **Format:** 60 questions, multiple choice (one correct answer) and multiple select (choose two). The item says how many to choose.
- **Time:** 100 minutes.
- **Language:** English.
- **Score:** 100 to 1000, passing score 720. The conversion from raw to scaled score is not published.
- **Style:** every question is a scenario. It describes a team, its constraints and usually a configuration or log excerpt, and asks what you would do. Expect 120 to 180 words per scenario.
- The exam is vendor-neutral.

| Domain | Weight |
|---|---|
| 1. Identity and least privilege | 25 % |
| 2. Resilience: retries, timeouts, health checks, replicas | 35 % |
| 3. Delivery: pipelines, rollbacks, configuration | 25 % |
| 4. Observability and incident response | 15 % |

## Sample question

A payments team runs a nightly job that calls a partner API. Since the partner moved to a shared plan, about 4 % of the calls return HTTP 429 between 01:00 and 01:20. The job retries every failed call immediately, up to ten times, and last week the partner temporarily blocked the account. The team has a contractual window that ends at 03:00, and the full run takes 35 minutes when nothing fails. The partner sends a `Retry-After` header with every 429. Current configuration:

```yaml
retries:
  max_attempts: 10
  delay_seconds: 0
  retry_on: [429, 500, 502, 503, 504, 400]
```

What should the team change first? (Choose one)

A. Raise `max_attempts` to 20 so that every call finishes before 03:00.
B. Honor `Retry-After`, add exponential backoff with jitter, and stop retrying on 400.
C. Move the job to 02:30, when the partner has less traffic.
D. Split the job into ten parallel workers to finish before the limit is reached.

Sample questions are illustrative. Exam content is confidential.
