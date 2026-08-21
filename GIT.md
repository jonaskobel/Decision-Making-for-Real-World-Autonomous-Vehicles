GIT COMMANDS:

GIT GENERAL WORKFLOW:
- working directory
- staging area (folder) -> stash changes or move to commit
- commits (folder) -> saved changes 
- push to github 


GIT SETUP:
- git config --global user.email "email: has to be the mail used on github"
- git config --global user.name "anything"


CREATE LOCAL REPOSITORY
- git init : create a repository in local folder
- Create files : status U (untracked)
- git add . or git add "file name" : status A (added) or M (modified) OR just do + in source control
- git commit -m "message" status - 

WORK ON LOCAL REPOSITORY:
- remove files from git from commit: git rm --cached -- filename (then delete file from disk)
- remove files from commit & delete from disk: git rm -- filename

- remove last commit: git reset --mixed HEAD~1 (then delete file from disk)
- remove just one file from last commit: git checkout HEAD^ -- dateiname
- update a commit if file changed: git commit --amend 

- view last commits: git log --oneline -> COMMIT_ID
- remove commit by COMMIT_ID: git rebase -i COMMIT_ID


BRANCHES: 
- git branch -M main : work on the main branch 

GITHUB:
- git remote add orgin "HTTPS from github" : To connect to repo on github
- git push -u origin main : to push files to the main branch on github

REMOVE FILES:
- git rm -cached -- filename
- git commit -m "message"
- git push


GIT BRANCHES:
- show branches: git branch
- create a new branch: git branch feature/test
- change branch: git switch feauture/test | (git checkout feauture/test)
- push branch to github: git push --set-upstream origin feature/test
- info: behind | ahead -> behind: wie viele commits sind in der main branch daazugekommen, ahead: wie viele commits sind wir vor der main branch seit dem Zeigpunkt
main: 
- branches zeigen immer auf einen commit 
- der head zeigt immer auf den zuletzt gepushten stand auf github (wird gepusht bewegt sich der head einen commit weiter)
- rename branch: git brand -m  feauture/test1 (von git brand -m  feauture/test) m steht für move 
- delete branch: git branch -d feature/test1 (local)
- delete brach from github: git push origin --delete feauture/test
- merge branches: git merge feauture/branch 


HELPERS:
- git status 