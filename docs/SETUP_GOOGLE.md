# Google Business Profile API & Pub/Sub Setup Guide

This guide provides the exact 9-step procedure to connect ReplyPilot to the live Google Business Profile (GBP) API and Google Cloud Pub/Sub. 

> [!TIP]
> While waiting for Google API approval, keep `GOOGLE_PROVIDER=mock` in your environment. ReplyPilot comes with a full-fidelity mock provider pre-loaded with standard review scenarios (C1–C14) allowing end-to-end development, testing, and UI verification offline.

---

## Step 1: Create a Google Cloud Project
1. Log in to the [Google Cloud Console](https://console.cloud.google.com/) using the agency's primary administrative Google Workspace account.
2. Click the project dropdown in the top navigation bar and select **New Project**.
3. Set the Project Name to `replypilot-prod` (or your agency's preferred naming convention).
4. Assign the project to your agency organization or leave the organization unassigned.
5. Record your **Project ID** and **Project Number** (visible on the Project Dashboard).

---

## Step 2: Enable Google APIs
Enable the required Google Business Profile APIs and Cloud Pub/Sub:
1. Navigate to **APIs & Services > Library**.
2. Search for and enable the following APIs:
   - **Google My Business API**
   - **My Business Account Management API**
   - **My Business Business Information API**
   - **My Business Notifications API**
   - **Cloud Pub/Sub API**

---

## Step 3: Request Business Profile API Access
New Google Cloud projects start with **0 Queries Per Minute (QPM)** for GBP endpoints until granted access by Google.
1. Access the official [Google Business Profile API Access Request Form](https://developers.google.com/my-business/content/prereqs#request-access).
2. Fill out the application details:
   - **Project Number**: Enter the numeric project number obtained in Step 1.
   - **Agency Details**: Company name, registered physical address, and phone number.
   - **Verified Website**: Corporate domain (e.g., `https://idmsmarttech.com`).
   - **Use Case Description**: 
     > *"Managing and replying to customer reviews on behalf of agency clients. The application aggregates review data, provides quality control and approval workflows for agency account managers, and publishes authorized owner replies to customer reviews via updateReply."*
3. Submit the request. Google typically reviews and approves applications within 3 to 7 business days. Continue local building and testing using `GOOGLE_PROVIDER=mock` in the meantime.

---

## Step 4: Configure OAuth Consent Screen
1. In Cloud Console, go to **APIs & Services > OAuth consent screen**.
2. Choose **External** user type and click **Create**.
3. Complete the app registration fields:
   - **App name**: `ReplyPilot`
   - **User support email**: Your agency support email (e.g., `support@idmsmarttech.com`)
   - **Authorized domains**: Your production domain (e.g., `replypilot.com` or `agency.idmsmarttech.com`)
   - **Developer contact information**: Your technical lead email.
   - **Privacy Policy URL**: `{APP_BASE_URL}/privacy`
   - **Terms of Service URL**: `{APP_BASE_URL}/terms`
4. Under **Scopes**, click **Add or Remove Scopes** and add:
   - `https://www.googleapis.com/auth/business.manage`
5. **Testing Mode**: Add internal agency testing emails to the **Test Users** list.
6. Once ready for external client onboarding, submit the app for verification to remove the "unverified app" screen.

---

## Step 5: Create OAuth 2.0 Web Client Credentials
1. Go to **APIs & Services > Credentials**.
2. Click **Create Credentials > OAuth client ID**.
3. Select **Web application** as the application type.
4. Set **Name** to `ReplyPilot Web Client`.
5. Under **Authorized redirect URIs**, add:
   ```
   {APP_BASE_URL}/api/v1/google/callback
   {APP_BASE_URL}/google/callback
   ```
   *(For local testing: `http://localhost:8000/api/v1/google/callback`)*
6. Click **Create** and securely save:
   - `GOOGLE_CLIENT_ID`
   - `GOOGLE_CLIENT_SECRET`
7. Update your `.env` or production Secret Manager with these credentials.

---

## Step 6: Set Up Cloud Pub/Sub for Real-Time Review Notifications
Pub/Sub provides instantaneous dispatches when customers post or modify reviews.

1. **Create Topic**:
   - Go to **Cloud Pub/Sub > Topics** and click **Create Topic**.
   - Topic ID: `replypilot-reviews` (Full resource name: `projects/{project-id}/topics/replypilot-reviews`).
2. **Grant Google System Publisher Permissions**:
   - Select the topic and click **Permissions > Add Principal**.
   - Principal: `mybusiness-api-pubsub@system.gserviceaccount.com`
   - Role: **Pub/Sub Publisher** (`roles/pubsub.publisher`).
3. **Create Push Subscription**:
   - Go to **Subscriptions > Create Subscription**.
   - Subscription ID: `replypilot-reviews-push`.
   - Select Cloud Pub/Sub topic: `replypilot-reviews`.
   - Delivery type: **Push**.
   - Push endpoint: `{APP_BASE_URL}/api/v1/google/pubsub`
   - Enable **Authentication** or configure `X-Goog-Pubsub-Token` verification header.
4. **Register Notification Settings per GBP Account**:
   - For each connected account, send a `PUT` request to the My Business Notifications API:
   ```http
   PUT https://mybusinessnotifications.googleapis.com/v1/accounts/{accountId}/notificationSetting
   Authorization: Bearer {access_token}
   Content-Type: application/json

   {
     "pubsubTopic": "projects/{project-id}/topics/replypilot-reviews",
     "notificationTypes": [
       "NEW_REVIEW",
       "UPDATED_REVIEW"
     ]
   }
   ```

---

## Step 7: Client Onboarding
There are two supported methods to connect client locations:

1. **Agency Manager Delegation (Recommended)**:
   - Ask the client business owner to add your agency's Google Account as a **Manager** on their Google Business Profile.
   - Once accepted, connect the agency Google account through ReplyPilot's `GET /google/connect`.
   - All managed client locations will automatically appear under **Locations**; map each location to its respective Tenant.
2. **Direct Client OAuth Connect**:
   - Send the client business owner their custom onboarding link: `{APP_BASE_URL}/onboarding?tenant_id={tenant_id}`.
   - The client signs in with their Google account and authorizes ReplyPilot.
   - Tokens are encrypted and stored in `google_connections`.
   - *Requirement*: The client's Google Business Profile must be verified by Google.

---

## Step 8: Production Smoke Test Procedure
Perform this verification before enabling automated publishing:

1. Connect a single test location owned by your agency.
2. Set the tenant publishing policy to `approve_all` via `PUT /tenants/{id}/policy`.
3. Ingest a test review (or post a real test review on the listing).
4. Verify the review arrives via Pub/Sub or polling and transitions to `ReviewStatus.NEW` -> `CLASSIFIED` -> `GENERATED` -> `HELD`.
5. Open the **Hold Queue** in the web dashboard, review the generated reply, and click **Publish Now**.
6. Open Google Maps / Google Search on the test listing and verify that the owner reply appears under the review.
7. Run the test location in `approve_all` mode for **48 hours** to verify stability, then toggle to `auto_all` or `auto_positive_only`.

---

## Step 9: Operational Quotas, Delays & Content Policies

### Rate Limits & Quotas
- **Standard Quota**: 300 requests per minute per project.
- **Handling 429 Errors**: ReplyPilot automatically applies exponential backoff with jitter on HTTP 429 (`GoogleRateLimitError`).
- **Burst Limits**: ReplyPilot restricts dispatches to a maximum of 5 replies per 10-minute window per location, and a configurable daily cap (default 50/day).

### Google Content Policies & Compliance
When configuring brand voice profiles, adhere strictly to Google's Business Profile policies:
- **No Incentives**: Never offer free items, discounts, or monetary incentives in exchange for reviews or review edits.
- **No Keyword Stuffing**: Never unnaturally repeat SEO search terms in reply text.
- **No Personal PII**: Never disclose private customer details (full legal names, credit card digits, insurance policy numbers, home addresses) in public replies.
- **Reply Visibility Delay**: Note that Google Maps may take between 5 to 60 minutes to index and display published replies to external searchers.
