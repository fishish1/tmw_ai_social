# **PRD: GTM Intelligence Platform (Project "Signal-to-Growth")**

**Status:** Draft / Specification

**Owner:** Founder, TextMe LLC

**Tech Stack:** FastAPI, HTMX, PostgreSQL, OpenAI, PRAW

---

## **1\. Executive Summary**

The GTM Intelligence Platform is an internal tool designed to automate the discovery and engagement of high-intent users on Reddit. By monitoring specific subreddits for "pain points" (e.g., lack of cell service, unreliable forecasts), the system uses LLMs to score lead quality and draft contextual responses. The goal is to drive organic acquisition for TextMe LLC products (TextMeWeather, TextMeAvy) with a 0% Customer Acquisition Cost (CAC).

## **2\. Target Audience & User Stories**

* **As a Founder/PM,** I want to be alerted to specific Reddit conversations where users are expressing frustration with current weather solutions so I can offer a direct alternative.  
* **As a Marketer,** I want the AI to draft responses that match the TextMe brand voice (helpful, technical, non-spammy) so I can maintain high community trust.  
* **As a Developer,** I want an internal dashboard that allows me to review, edit, and post responses without leaving the application.

## **3\. Functional Requirements**

### **3.1 Data Ingestion (The Signal)**

* **Reddit Polling:** Utilize PRAW to monitor a configurable list of subreddits (e.g., `r/backcountry`, `r/skiing`, `r/hiking`).  
* **Keyword Discovery:** Support tracking of specific phrases such as "no cell service," "offline weather," "Dillon snow report," or "best weather app."  
* **Deduplication:** The system must store `post_id` and `comment_id` in PostgreSQL to ensure no lead is processed or presented more than once.

### **3.2 Intelligence Engine (The Brain)**

* **Intent Classification:** Use GPT-4o to categorize posts into:  
  * *High Intent:* User is actively looking for a solution.  
  * *Pain Point:* User is complaining about a problem TextMe solves.  
  * *General:* Related topic but no immediate action needed.  
* **Sentiment Scoring:** Assign a 0-10 score based on the relevance to TextMe LLC product features.  
* **Draft Generation:** Automatically generate a response draft that references the specific details of the user's post while highlighting TextMe’s value proposition (e.g., SMS-based delivery).

### **3.3 Internal Web UI (The Cockpit)**

* **Lead Dashboard:** A clean, HTMX-powered list of "Active Leads" sorted by relevance score.  
* **Lead Detail View:** Show the original Reddit post content alongside the AI-generated draft.  
* **Editing & Submission:** A text area to modify the AI draft and a "Submit to Reddit" button that executes the PRAW reply command.  
* **Status Tracking:** Ability to mark leads as "Engaged," "Ignored," or "Archive."

## **4\. Technical Architecture**

### **4.1 Backend (FastAPI)**

* Asynchronous endpoints to handle long-running LLM calls.  
* Background tasks (via `BackgroundTasks` or `Celery`) to poll Reddit every 15–30 minutes.

### **4.2 Frontend (HTMX \+ Tailwind)**

* **Low-JS Interactivity:** Use `hx-get` for refreshing the lead list and `hx-post` for submitting responses without page reloads.  
* **Responsive Design:** Tailwind CSS for a professional, "Principal-level" internal utility look.

### **4.3 Data Model**

* **Leads Table:** `id`, `reddit_id`, `source_url`, `author`, `content`, `intent_category`, `relevance_score`, `ai_draft`, `status`, `created_at`.

## **5\. Non-Functional Requirements**

* **Security:** The tool must be hosted internally or protected via basic authentication/middleware to ensure internal lead strategy remains private.  
* **Performance:** UI interactions (loading lead details) should be under 200ms using HTMX partials.  
* **Rate Limiting:** Must adhere to Reddit API and OpenAI API rate limits to avoid account flagging.

## **6\. Success Metrics**

* **Volume:** Number of high-intent leads identified per week.  
* **Efficiency:** Reduction in time spent manually browsing Reddit for marketing opportunities.  
* **Conversion:** Number of beta sign-ups or app downloads attributed to Reddit engagement (tracked via custom UTMs in the responses).

