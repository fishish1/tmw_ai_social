### **1\. System Components**

The system consists of two primary parts:

* **The Processor (`engine.py`):** A Python script you run manually to fetch data from Reddit, filter it through the LLM, and update a local database.  
* **The Dashboard (`index.html`):** A single local HTML file that reads from the database and allows you to review, edit, and trigger posts.

---

### **2\. Refined Technical Requirements**

#### **2.1 Persistence (The Local Database)**

Even a simple script needs memory to track which Reddit threads have been seen and which drafts have been approved.

* **Storage:** SQLite (`leads.db`).  
* **Tables:**  
  * `leads`: Stores `reddit_id`, `subreddit`, `original_content`, `ai_draft`, `relevance_score`, and `status` (e.g., `PENDING`, `APPROVED`, `REJECTED`, `POSTED`).

#### **2.2 Processing (The Python Script)**

You will manually trigger this script when you want to "hunt" for new leads.

* **Reddit Discovery:** Uses **PRAW** to scan a defined list of subreddits (e.g., `r/backcountry`, `r/skiing`) for keywords like "offline weather."  
* **AI Drafting:** For any new high-relevance post, the script calls the **OpenAI API** to generate a draft.  
* **Output:** The script updates the SQLite database with new entries.

#### **2.3 The User Interface (Local HTML)**

A clean, single-page UI built with **Tailwind CSS** (via CDN) and vanilla **JavaScript**.

* **View Leads:** Displays a list of cards for all "PENDING" leads. Each card shows the original Reddit post and an editable text area containing the AI draft.  
* **Actions:** \* **"Approve & Post":** Sends a signal to the backend to publish the response to Reddit.  
  * **"Reject":** Moves the lead to a "REJECTED" status so it disappears from the view.  
  * **"Save Draft":** Updates the SQLite database with your manual edits without posting yet.

#### **2.4 The Local "Bridge"**

To make a "Post" button work from a local HTML page, you need a tiny listener to execute the Reddit command.

* **Mechanism:** A minimal **Flask** or **FastAPI** script (less than 50 lines of code) that serves the `index.html` on `localhost:8000`.  
* **Responsibility:** It listens for a single POST request from the HTML page containing the `reddit_id` and the `final_text`, then uses PRAW to submit the comment.

---

### **3\. Required Environment & Credentials**

To operate this locally, the following must be present in a `.env` file:

* `REDDIT_CLIENT_ID` & `REDDIT_CLIENT_SECRET`: From your Reddit App dashboard.  
* `REDDIT_USERNAME` & `REDDIT_PASSWORD`: The account the tool will post from.  
* `OPENAI_API_KEY`: To power the drafting engine.  
* `DATABASE_PATH`: Local path to `leads.db`.

---

### **4\. Simplified File Structure**

Plaintext  
gtm-tool/  
├── engine.py       \# Logic: Scrape Reddit \-\> OpenAI \-\> SQLite  
├── app.py          \# Minimal server: Serves index.html & handles the "Post" button  
├── templates/  
│   └── index.html  \# The local UI  
├── leads.db        \# The SQLite database  
└── .env            \# Credentials

### **5\. Principal-Level Performance Note**

While this setup is simple, it fulfills the "Product Management" requirement for the Greenhouse role by:

1. **Defining a strict Human-in-the-Loop protocol** to ensure brand safety.  
2. **Creating a proprietary data asset** (your SQLite lead database).  
3. **Reducing GTM friction** by centralizing discovery and engagement into a single local click.

