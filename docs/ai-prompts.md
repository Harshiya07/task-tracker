# AI prompts

The prompts you actually used, in the order you used them, grouped by what you were trying to achieve. For each significant one: what you asked, what you got back, and what you had to correct.

Include at least one prompt that produced something wrong, and what you did about it.

If you did not use AI at all, say so here, and describe your process instead.

## How I used AI

I used Claude Code (Claude Opus 5.5) throughout. It explained the brief and the ideas I needed, and reviewed my code. I wrote the application code myself. Claude wrote these documents from the updates I gave it after each step, and I checked them. Prompts are copied as I typed them; pasted copies of the brief are left out.

## 1. Understanding the brief

### Prompt

> tell me what it is exactly n then we will start working on it

> so basically i have to build an app.

> where does it say that we need to make a app. is it just website or something? [...] u need to complete all the 10 goals they have listed that is mandatory to do so

### What I got

A summary of the ten goals and what is being judged, a suggested build order, and a suggestion to use Next.js and TypeScript.

### What I corrected

The stack. Next.js was suggested before I had said which languages I know (see the next section).

## 2. Choosing a stack I can explain

### Prompt

> i need to explain this software so i need to use tech stack that i know idk typescript n next.js i do know postregresql i think i can learn typescript but idk.

> i am comfortable in python and cpp and sql n postregre sql for database. [...] do we need to have authentication system therefore need a firebase or what ? [...] guide me how to achieve all of these 10 goals first n how to go about it then will start the project

> can u explain each goal and how we will achieve it like using what technology and what path since i need to explain it ahead also what is flask i have no idea explain that too.

### What I got

A switch to Flask with plain SQL, the reason Firebase is not needed (users and hashed passwords can live in PostgreSQL), and how each goal could be built.

### What I corrected

I had believed the project was mostly about analytics. It is mostly about rules and data; the dashboard is only one of ten goals.

## 3. Changing from AI-written code to my own

### Prompt

> Yes, use Harshiya07

Claude then generated a complete working version of the app in one session.

> hey claude. i want to build this project on my own from project i dont want you to mke it for me. so help me do that

### What I got

A complete app that passed its own tests, but that I had not written. After my second prompt, Claude switched to explaining each step and reviewing my work.

### What I corrected

This is the main thing that went wrong. Generating everything at once would have left me unable to explain the code, which the brief calls the most common way to fail. I set that version aside and started again myself (decisions.md, Decision 2).

## 4. Setting up the project

### Prompt

> lets start tell me what to do first lets start. from the beginning

> keep the principles of system design in mind because i think they will be judging that [...]

> in step 5 what is th ename of the folder that i need to open ?

> no such folder as tash tracker in doc

### What I got

Setup steps (project folder, virtual environment, first Flask page, first commit), and the design principles to apply. The missing folder turned out to be because this computer has two Documents folders: the commands used the local one, but File Explorer shows the OneDrive one.

### What I corrected

I kept the project outside OneDrive, so that it would not try to sync the virtual environment.

## 5. Git and GitHub

### Prompt

> also u will be giving a reason to my steps that u will be writing and that i need to push it on git or commit tell me the diff between push n commit keep that in mind too.

### What I got

The difference between a commit (a snapshot saved on my computer) and a push (uploading commits to GitHub), plus the steps to create the repository and connect it.

### What went wrong

- I ran `pip install` before turning on the virtual environment, so the libraries went into my computer's main Python instead of the project's. I reinstalled them with the environment turned on.
- `pip freeze > requirements.txt` in Windows PowerShell 5 saved the file as UTF-16, which GitHub shows as a binary file and some tools cannot read. I saved it again as plain text.
- When this Claude session was moved into my project folder, the Claude app copied in the earlier AI-generated version of the app. Claude noticed before anything was committed and moved those folders to the Recycle Bin.

## 6. Documentation

### Prompt

> i want you to do my docs part on your own like i will build the whole thing but the documentation part u will do i will give updates after completing the tasks u gave u will write what i did n why i did it in all of the respective files

> i hv done the above teps add what i did on ur ow please

### What I got

These documents, written from my updates and checked by me before each commit.
