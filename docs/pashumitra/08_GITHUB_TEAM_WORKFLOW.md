# 08 – GitHub Team Workflow

Repository: https://github.com/KrishSolanki197/Odoo-JG-Hackathon-2027
Main branch: `main`.

## Team setup
- Team leader invites each registered team member as collaborator with the minimum required Write access.
- Each member accepts the invitation and confirms the repository opens.
- Add the assigned mentor and evaluator as collaborators as instructed by the organiser/portal.
- Confirm each contributor has Git configured with their own name/email and uses their own GitHub account.

## File ownership
Before coding, assign clear ownership so two people do not edit the same files simultaneously. Example:
- Member A: owner/pet/enquiry models and views.
- Member B: appointment/staff/resource models and views.
- Member C: consultation/vaccination/boarding models and views.
- Team leader: module integration, security, manifest, inventory/accounting integration, dashboard and final QA.
Adapt to actual team size and skills. Everyone must make their own meaningful commits.

## Safe daily commands
```bash
git clone https://github.com/KrishSolanki197/Odoo-JG-Hackathon-2027.git
cd Odoo-JG-Hackathon-2027
git switch main
git pull --rebase origin main
```

After working on assigned files:
```bash
git status
git add <your-owned-files>
git commit -m "feat: add pet profile management"
git pull --rebase origin main
git push origin main
```

Use descriptive messages, for example:
- `feat: add owner and multi-pet registry`
- `feat: implement appointment conflict validation`
- `feat: add vaccination due tracking`
- `feat: add kennel date-range reservations`
- `fix: prevent grooming resource overlap`
- `test: cover boarding capacity rules`
- `docs: add setup and testing instructions`

## Team rules
- The organiser's email asks team members to push at least once every hour; follow the live instructions.
- The organiser asks for individual member commits; do not have one person commit everyone else's work.
- Keep final integrated code in `main` as required by the event email.
- Pull before editing shared files.
- Do not use force-push on the shared branch.
- Coordinate shared files (manifest, root imports, menus, access CSV) with the team leader.
- Never commit passwords, API tokens, `.env`, database ZIPs, PostgreSQL dumps, filestore backups or private customer data.
- Verify the project still installs after integration.
