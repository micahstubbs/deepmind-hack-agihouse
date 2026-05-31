# How to use a temporary account for a hackathon?

Source: [goo.gle/hackathon-account](http://goo.gle/hackathon-account) (Google DeepMind / Google Cloud hackathon onboarding)

> Note: The original document contains inline screenshots. They are omitted here; placeholders like `[screenshot: ...]` mark where they appear.

Are you participating in a hackathon sponsored by Google DeepMind or Google Cloud? Congratulations — we're glad to have you and we hope you're going to have a great time!

For this hackathon you're using temporary accounts with a very high quota so you can tinker with the Google DeepMind models as much as you want.

**Important note**: the account will be deleted very fast after the hackathon (like the next day), so save everything you want to keep (code, assets, etc.).

**Also very important**: be careful not to publish your API keys in your code when you push it to GitHub. If you do, we'll kill all API keys from your project and you won't understand why nothing is working anymore.

**And the most important**: DO NOT ABUSE your projects. If we see usage on your project that doesn't seem to correspond to a normal hackathon (thousands of requests, for example) we reserve the right to (1) disqualify you, and (2) prevent you from attending any other hackathon.

## Do I absolutely need to go through that process?

No, you do not absolutely need to use these temporary accounts. There are plenty of things you can do with [AI Studio](http://ai.studio) and a free-tier project.

For example, the free-tier rate limits as of March 2026 are published at <https://aistudio.google.com/rate-limit>. `[screenshot: free-tier rate limits]`

You can also use [AI Studio Build](http://ai.studio/build) to vibe-code apps for free; those apps can use the Gemini models for free using your free-tier limits.

### Then why do I need those accounts?

Having a paid project, like the one that comes with the temporary account, lets you:

- Have higher rate limits (cf. <https://aistudio.google.com/rate-limit>)
- Use the paid models such as 3.1 Pro, Veo (but please don't create hundreds of them through the day — it's still expensive) or Nano-Banana Pro/2
- Use Cloud Run (but remember it will be taken down the next day)

## How do I use this temporary account?

### 1. Log in to the account

We recommend creating a new Chrome (or equivalent) profile and then logging in to this account by opening [AI Studio](http://ai.studio) and typing the email and password you were given.

### 2. Import the project in AI Studio

1. Open [aistudio.google.com/api-keys](http://aistudio.google.com/api-keys)
2. Click "Import project" `[screenshot: Import project button]`
3. Select the project that has been created for you `[screenshot: project selector]`
4. Click "Import" `[screenshot: Import confirmation]`

### 3. Get your API key

Now that the project is imported, open [aistudio.google.com/api-keys](http://aistudio.google.com/api-keys) to find your API key — it should be tier 3. `[screenshot: tier 3 API key]`

If you don't see one, create it using the "Create API key" button in the top-right corner. `[screenshot: Create API key]` Now you're good to go!

**Important:** Do NOT hardcode the API key in your code and push it publicly on GitHub, or the account will be automatically closed.

### 4. Vibe-code in AI Studio Build with 3.1 Pro and higher limits

If you want to vibe-code in AI Studio, take full advantage of your Tier 3 account and enable "max mode" to use Gemini 3.1 with high quota.

1. Open [ai.studio/build](http://ai.studio/build)
2. Click the settings icon in the top-right corner `[screenshot: settings icon]`
3. In the new menu that opens on the right, change the model and select Gemini 3.1 Pro `[screenshot: model selector]`
4. Click "you're currently using free tier requests" and select the API key you just created. It should now look like this: `[screenshot: API key selected]`

You should now have no more quota issues for the day!

#### Tips when vibe-coding

See this [blog post](https://dev.to/googleai/vibe-coding-in-google-ai-studio-my-tips-to-prompt-better-and-create-amazing-apps-3kcp) for full details. In short:

- Use [Stitch](https://stitch.withgoogle.com/) to make initial designs for your app
- Save your progress (with GitHub, for example) and learn to fall back on a previous working version if the AI starts misbehaving
- Start small (with your core feature), then slowly expand
- Split your code to have one file per feature or sub-feature
- Force the AI to document everything

Here's how to add a custom system instruction in AI Studio:

1. Open the settings again (button in the top-right corner)
2. Click "System instructions" to set them `[screenshot: system instructions]`

And here are the ones we recommend:

```
## Coding/documenting guidelines

* Create a file per feature or related features, split as much as possible in different files;
* add docstrings to all functions to explain what they do;
* start each file with a long comment explaining in detail what the feature is about and the different use cases;
* maintain a `Design.md` document at the root of the app that documents all the features of the app;
* log as info all function calls (with their parameters) and log all genai calls with all their parameters (model used, prompt, config) and their outputs, just strip inline data;
* group all configurable items (like model names) in a centralized file;
* always create a way to test the scripts without altering the data;
```

**Important note**: the account will be deleted very fast after the hackathon (like the next day), so save everything you want to keep (code, assets, etc.).

## Q&A and common issues

### Something doesn't work

Contact the organizers.

### Do I absolutely have to use AI Studio?

No, you can use whatever you want; if you need to use one of the DeepMind models elsewhere, just use the API key from your temporary project.

### Can I use the account in Antigravity?

You should be able to, but it won't give you more quota sadly.

### Can we share the project within the team?

Yes — both team members just log in using the same account.

### Can we keep the account after the hackathon?

No, sorry — it's not possible. There's nothing we can do to prevent it from being deleted, so export all your work at the end of the day.

### I'm getting a lot of 503 / "model overwhelmed" errors

It's likely you're trying to use a recently released model that is suffering from its success. Switch to an older model or implement a retry system.
