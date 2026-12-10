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

## 6. Designing the first tables

### Prompt

> idk sql too much plz tell me wht to do n i will do just make no wrong choices n we will work on it together .

> where sould i write the sql code in postgresql ?

### What I got

The SQL for the users, projects and project members tables, with an explanation of each line and the reason for it. Claude pointed out that goal 1 needs a third table, for project membership, which I had not included. It also explained why the SQL goes in a file in the project, rather than being typed into pgAdmin: the file goes into Git and can be run again on the hosting service.

### What I corrected

I typed the SQL in myself rather than pasting it, so that I would understand each line.

## 7. Resetting the PostgreSQL password

### Prompt

> i dont remeber my postgresql password n is it installed on my system ?

> i can change password only but i cant find sql on my system

> reload configuration is not opeing

> [the error from `Restart-Service`: "Cannot open postgresql-x64-18 service"]

### What I got

Steps to reset the password: temporarily allow logins without a password from this computer, set a new password, then turn the check back on. Claude first suggested creating a separate database that needs no password, but I preferred to reset the main one.

### What went wrong

- The "Reload Configuration" shortcut would not open, so I restarted the PostgreSQL service instead.
- `Restart-Service` failed because my PowerShell window was not running as administrator.
- After I set the password, Claude checked and found that logins without a password still worked, because I had not yet switched the setting back. I switched it back, and Claude confirmed that logins without a password were refused.

## 8. Connecting to the database and building login

### Prompt

> also i need to wrap it up quickly. this project so lets work faster but faster does not mean that u will start skipping things. skip nothing we will do everything as planned just in less time

> [an error ending in: password authentication failed for user "postgres"]

> i made the auth.py file did all the changes but its not working properly like i cant see the login page on the server

> it shows a blank screen maybe coz we didnt put anyhting in these html files

> what is the email n password for these

> template not found error again on server

### What I got

Code for `db.py`, the `create-user` command, `auth.py` and three templates, with the reasons in code comments. Claude switched to larger steps, with fewer messages, as I asked.

### What went wrong

- **The database rejected the password.** I had left the placeholder text `YOUR_PASSWORD` in `.env`. Claude checked the line's format without displaying the password, and I put in the real one.
- **The login page did not appear.** I had not added the `register_blueprint` line to `app.py`, and the `templates` folder did not exist yet.
- **A blank page.** I had created the template files but left them empty.
- **"Template not found" after logging in.** I had named a file `home.htm` instead of `home.html`. Claude found it by listing the exact file names.
- **Forgotten test passwords.** Passwords are stored only as hashes, so they cannot be looked up; an account has to be deleted and created again. This is the intended behaviour.

## 9. Tasks, status rules and history

### Prompt

> [the psql output showing `ERROR: relation "projects" already exists` and `syntax error at or near "EXISTSproject_members"`]

> i cannot create a tsk inside web poject

### What I got

Step 7, which Claude first built in a separate scratch copy and tested with over 30 checks before giving it to me. One of those checks failed, but Claude found the test itself was wrong: the task in it was already Done, so a different rule correctly refused first. Claude fixed the test, not the code.

### What went wrong

- **Editing `schema.sql`.** I missed `IF NOT EXISTS` on one line and left out a space on another. The new tables were still created, and the two lines were fixed.
- **No "New task" link.** I had added the tasks query to `projects.py` but not the Tasks section to `project.html`.
- **Design change found while building.** The way `db.py` saved changes would have kept half-finished changes after a rejected action. It now saves only successful requests (decisions.md, Decision 11).

## 10. Assignment

### Prompt

> done everything

### What I got

Step 8, tested by Claude in a scratch copy first. Then, because my own testing had not tried the status moves, Claude ran its 45 checks against a copy of my code on a throwaway database, to catch typing mistakes. All passed.

### What went wrong

- I had pasted the Tasks section of `project.html` twice, so the project page showed the list twice. It also stopped one of Claude's scripted edits from applying, which made one scratch test pass for the wrong reason. Claude noticed, made the test stricter, and gave me a whole replacement file instead of an edit.

## 11. Deployment

### Prompt

> why r we using supabase and render and are we bulding a mobile app dince readme says only live dashboard also what is the use flask

> i dont see the session pool tab in supabase

> [screenshots of Supabase's Connect window, and of Chrome's "Dangerous site" warning on my live site]

### What I got

An explanation that "live application" means a website reachable at a public link, not a mobile app, and what Flask, Render and Supabase each do. Then step-by-step deployment instructions, corrected as I hit each problem.

### What went wrong

- **Wrong password in the connection string.** I first used my local PostgreSQL password; Supabase has its own.
- **Special characters in the password** broke the link. I encoded them with Python's `urllib.parse.quote`.
- **A hidden line break** at the end of the copied link made the database name `postgres` plus a new line. Removed with `.Trim()`.
- **Chrome's "Dangerous site" warning.** Brand-new sites on free hosting with a login form are sometimes flagged automatically. I checked that nothing was wrong with the site and reported the false flag to Google.
- Claude's first instructions said to look for a "Session pooler tab"; in the current Supabase layout it is under **Connect → Direct → Connection Method**.

## 12. Dashboard and overdue alerts

### Prompt

> who is nobody / no graph visible only rows / no nav bar 1 on alerts / rahul can unassign rahul from tasks and can assign as well / no place t click done

> the manager can change who is on list. does that not mean that he can assign n the member cannot

### What I got

Step 10, which Claude built and tested with 26 checks before giving it to me. When I tested it, most of what looked wrong was the app following the rules: no bars because nothing had been completed yet, and no Done button because the task had an unfinished blocking task. Two things were improved: "Nobody" was renamed "Unassigned", and the chart bars got a grey background so the chart is visible even when empty.

### What went wrong

- **"Could not build url for endpoint 'home'".** I had not yet changed the three links to the old home page.
- **My disk filled up** (0 GB free). Claude found it from the error code and checked that no project file had been damaged before I continued.
- **Who may assign.** I thought "change who is on a project" meant assigning. It means project membership; see decisions.md, Decision 18.

## 13. Bulk changes, CSV export, design and demo data

### Prompt

> the dashboard does not look pretty is very bland in design n aesthetics. i want you to use blue purple white and its other tones to make it look presentable with drop showdow on buttons n good formatting on fiters n drop downs

> also i want data to be added to my dashboard to show each n every feature like rignt now only 2 ppl in the sheet i want 2-3 managers n 8-10 members in the list

> can multiple mangers hv multiple projects can 2 managers work on same project

### What I got

Step 12: bulk changes and CSV export (29 checks, all passed), a stylesheet that Claude also checked in a browser, and a demo-data command tested on a copy of a database that, like mine, already had projects. Claude explained that every manager can manage every project, and that a manager must also be a project member to be assigned its tasks.

### What went wrong

- **The live site was out of date.** After this step, Claude checked the live site and found the pages from Steps 10 to 12 answered 404. Render had not deployed anything since the first deployment.
- **Two first versions of the demo data would have failed on my database:** it used the project key WEB, which I already had, and its history used a field name that did not match the app's. Both were caught in testing before I got the code.

## 14. Documentation

### Prompt

> i want you to do my docs part on your own like i will build the whole thing but the documentation part u will do i will give updates after completing the tasks u gave u will write what i did n why i did it in all of the respective files

> i hv done the above teps add what i did on ur ow please

### What I got

These documents, written from my updates and checked by me before each commit.
