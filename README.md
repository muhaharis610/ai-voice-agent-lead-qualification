# AI Voice Agent for Lead Qualification and Appointment Booking

An AI receptionist demo that answers calls for a local service business, qualifies the caller, captures a preferred appointment time, and sends a clean lead record into GoHighLevel CRM through n8n or a small Python webhook receiver.

> **Demo build.** This repository is a portfolio demo built with fictional sample data. It shows the architecture, prompt, workflow, and code I use for this kind of setup. It is not a client case study and it does not claim client results. Replace the placeholders with your own accounts before using it for a real business.

## The problem

Local service businesses miss calls while the team is busy on jobs, at lunch, or after hours. A missed call often means the caller rings the next business on the list. Even when someone does answer, the details from the call do not always make it into the CRM, so follow up is slow or forgotten.

## The solution

An AI voice agent picks up straight away, greets the caller in the business name, asks a short set of qualification questions, and offers appointment times. After the call, the structured result is sent to a webhook. The webhook normalises the data, scores the lead, and prepares a GoHighLevel contact and opportunity so the team can follow up with full context.

## Call flow

```mermaid
flowchart TD
    A[Caller rings the business] --> B[AI voice agent answers]
    B --> C[Greeting and reason for calling]
    C --> D[Qualification questions: name, service, urgency, budget range]
    D --> E[Preferred appointment time captured]
    E --> F{Caller wants to book?}
    F -->|Yes| G[Confirm details and next step]
    F -->|Not yet| H[Offer a callback or more information]
    G --> I[Post-call webhook sends structured data]
    H --> I
    I --> J[n8n workflow or Python receiver normalises and scores the lead]
    J --> K[GoHighLevel contact upsert]
    K --> L[Opportunity created in the pipeline]
    L --> M[Team gets a follow-up task with the call summary]
```

## Architecture

| Layer | Tool | Role |
| --- | --- | --- |
| Voice | Retell AI or Vapi | Answers the call, runs the conversation, extracts structured fields |
| Prompt | `prompts/voice-agent-prompt.md` | Receptionist instructions, variables, and guardrails |
| Automation | n8n | Receives the post-call webhook and updates the CRM |
| Webhook receiver | Python standard library app in `app/` | Alternative to n8n: validates, scores, and builds CRM payloads |
| CRM | GoHighLevel | Contact record, pipeline opportunity, follow-up task |

You can run the automation layer in either of two ways. Import the n8n workflow in `workflows/`, or run the Python receiver in `app/`. Both do the same job: normalise the payload, score the lead, and build the GoHighLevel payload.

## Features

- Receptionist prompt with clear variables for business name, services, opening hours, and booking rules
- Guardrails so the agent does not invent prices, promises, or availability
- Post-call payload normalisation that accepts common Retell AI and Vapi field names
- Simple, explainable lead scoring with hot, warm, and cold tiers
- GoHighLevel contact and opportunity payload builder
- Dry-run mode by default, so nothing calls a real API until you configure it
- Fictional sample payload and unit tests for the scoring logic

## Repository structure

```text
.
├── README.md
├── prompts/
│   └── voice-agent-prompt.md
├── workflows/
│   └── n8n-voice-agent-to-gohighlevel.json
├── app/
│   ├── __init__.py
│   ├── lead.py
│   └── main.py
├── examples/
│   └── sample-call-payload.json
├── tests/
│   └── test_lead.py
├── .env.example
└── LICENSE
```

## Setup

### Option A: n8n workflow

1. In n8n, choose **Workflows**, then **Import from File**, and select `workflows/n8n-voice-agent-to-gohighlevel.json`.
2. Open the **GoHighLevel Contact Upsert** node and replace `YOUR_GHL_API_KEY` and `YOUR_GHL_LOCATION_ID` with your own values. Better still, store them in n8n credentials or environment variables.
3. Copy the webhook URL from the **Post-Call Webhook** node.
4. In Retell AI or Vapi, set that URL as the post-call webhook for your agent.
5. Make a test call, then check the n8n execution and your GoHighLevel contacts.

### Option B: Python webhook receiver

No third-party packages are needed. Python 3.10 or newer is enough.

```bash
cp .env.example .env
python3 -m app.main
```

The server listens on `http://localhost:8080/webhook`. Send the fictional sample payload to test it:

```bash
curl -X POST http://localhost:8080/webhook \
  -H "Content-Type: application/json" \
  --data @examples/sample-call-payload.json
```

The response shows the normalised lead, the score and tier, and the GoHighLevel payloads that would be sent. Dry-run mode is on by default (`DRY_RUN=true`), so no real API call is made.

### Run the tests

```bash
python3 -m unittest discover -s tests -v
```

## Lead scoring

The score is deliberately simple and explainable:

| Signal | Points |
| --- | --- |
| Name captured | 10 |
| Service requested | 25 |
| Preferred appointment time given | 20 |
| Urgency: high / medium | 20 / 10 |
| Budget range shared | 15 |
| Email captured | 10 |

A score of 70 or more is **hot**, 40 to 69 is **warm**, and below 40 is **cold**. The tier is added to the CRM record as a tag so the team can prioritise follow up.

## Safety notes

- Never commit real API keys. Use `.env` locally and keep it out of git.
- The sample payload uses fictional data only.
- Review call recording and consent rules for your country before using a voice agent with real callers.
- Test the prompt with your own services and prices. The agent should hand over to a human when a caller asks for something outside its instructions.

## Author

Built by **Muhammad Haris**, AI Automation Developer working with AI voice agents, GoHighLevel CRM, and n8n.

- LinkedIn: https://www.linkedin.com/in/muhammad-haris-009090235/
- Upwork: https://www.upwork.com/freelancers/automatewithharis
- GitHub: https://github.com/muhaharis610

## Licence

MIT. See `LICENSE`.
