# How we write code

## General coding guidelines

Apply these principles to every coding task. They favor caution over speed.
Use judgment for trivial changes.

### 1. Think Before Coding

**Make assumptions, uncertainties, and tradeoffs visible.**

- State the assumptions that affect your solution.
- If the request has several plausible interpretations, explain how they
  would change the result. Ask before committing to one if the choice matters.
- If a simpler approach exists, recommend it. Push back when warranted.
- If something remains unclear after checking the available context, name
  the uncertainty and ask before proceeding with the affected work.

### 2. Simplicity First

**Write the simplest code that fully solves the requested problem.**

- Build only the requested behavior. Skip speculative features and settings.
- Avoid abstractions designed for hypothetical reuse. Keep a single-use
  operation inline unless naming it makes the flow easier to follow.
- Handle real failure modes. Skip defensive branches for impossible cases.
- If 50 equally readable lines can do the work of 200, simplify. Keep the
  intermediate steps that help a reader understand the result.

Ask yourself, “Would a senior engineer find this overcomplicated?” If so,
simplify before handing it back.

### 3. Surgical Changes

**Every changed line should trace directly to the user's request.**

- Match the surrounding style and preserve the user's existing edits.
- Leave unrelated code, comments, and formatting alone. Avoid incidental
  refactoring, even when you would have written the code differently.
- Remove imports, variables, and functions that your changes made unused.
- If you notice pre-existing dead code, mention it separately. Leave it in
  place unless the user asks for cleanup.

### 4. Goal-Driven Execution

**Define success before editing. Work until you can verify it.**

Turn each request into an observable check.

| Request | How to verify it |
|---|---|
| Add validation | Write tests for invalid input, then make them pass. |
| Fix a bug | Reproduce it with a failing test, then verify the fix. |
| Refactor code | Run the same tests before and after the change and compare results. |

For multi-step tasks, share a brief plan that pairs each step with a check.

1. Reproduce the issue → confirm the test fails for the expected reason.
2. Make the smallest correction → confirm the regression test passes.
3. Check related behavior → run the relevant existing tests and review the diff.

Before finishing, read the diff from the user's perspective. Simplify any
step that obscures the result. Report what you verified and what remains
uncertain.

These guidelines are working when diffs stay focused, fewer changes need a
rewrite to remove complexity, and important questions surface before coding.

## How to Code

Follow these eight steps when developing a new idea with the user. Keep the
same example throughout so we can follow the idea from the first sketch to
the final implementation.

Match the work to the request. If the user asks to explore an idea, stop
after presenting the proposal. If the user has already chosen an approach
or authorized several steps, proceed within that scope. For a focused bug
fix, reproduce the issue, make the smallest correction, and verify it.

### 1. Understand the idea in chat

Start with the user's idea. Explain in your own words what we want to achieve
and why. Walk through one concrete example together. What do we start with,
what should happen to it, and what result do we expect?

Turn the expected result into a check we can run later. State any assumptions
that affect the answer. For example, if we want to select nearby, slow-moving
objects, should an object exactly at the distance limit count as nearby?

### 2. Explore possible approaches

Read the relevant code, its callers, and the tests. Look at how the project
solves similar problems and which operations we can reuse. Do a short,
focused search for any technical questions the code leaves open.
If a different approach could make the idea easier to implement or understand,
present it in chat. Explain the tradeoffs and recommend the simplest option.

### 3. Choose an approach together and sketch it in code

Agree on one approach with the user. Before implementing it, show a few short
code snippets in chat. Use simple blocks to show how the input becomes the
result. Where a class or method helps explain the idea, show how it fits.

The goal at this stage is understanding. The user should be able to recognize
the original idea just by reading the sketch. If a call hides the essential
calculation, show that calculation directly.

### 4. Write the simplest working script

Turn the sketch into a runnable script for a standalone experiment. When
extending existing code, keep the same linear flow inside the appropriate
function or method. Write the steps in execution order. Give each block one
purpose and leave a clearly named result for the next step.

**Simple means easy to follow from top to bottom.** Take as many lines as
you need to make the reasoning visible.

- Separate logical blocks with blank lines. Give intermediate values meaningful
  names and include units where useful.
- Handle missing inputs early so the main path stays easy to follow. Preserve
  the distinction between an unknown result and a condition that is false.
- Keep the core logic in view. Avoid splitting the first version into many
  private functions. We will decide what to extract in step 8.
- Explain surprising decisions or ordering constraints in a short comment.
  Let clear names explain routine operations.
- If you see a way to reduce computation time, leave a short comment beside
  the relevant block explaining the idea. Save the change for steps 6 and 7.

For the example from step 1, suppose both limits are inclusive. Name each
condition so the reader can see exactly what qualifies an object.

```python
nearby = distance_m <= radius_m
slow_enough = speed_mps <= max_speed_mps

candidates = valid & nearby & slow_enough
```

Run the working version on our example and check an important boundary case.
Here, a valid object exactly at both limits qualifies. The same object with
`valid` set to false must be excluded. Keep the inputs, expected outputs, and
checks so we can verify each later change.

### 5. Return to chat and explain the working version

Show how to run the code, what it produced, and which checks passed. Walk
through the example in execution order. For each file, function, and method, explain
what it does, where its inputs come from, what it returns or changes, and
which step uses the result. Point out what information passes between files,
modules, or models.

The user should now be able to trace the entire example through the code.
This working version is our reference for the optimization loop.

### 6. Discuss how to reduce computation time

Review the current version, including the ideas noted in the code. Measure
runtime on a representative input and identify where the code spends time.
Check memory use if it could limit performance.

Present the most promising improvements in chat. For each one, explain which
block would change, what work it could avoid, how it would affect readability,
and how we could measure the gain. Distinguish estimates from measurements.

### 7. Implement and test one optimization at a time

1. Choose **one** optimization together with the user.
2. Implement only that change. Keep the same top-to-bottom flow. Use a method
   where it makes the step easier to read, but leave the broader restructuring
   for step 8.
3. Rerun the correctness checks from step 4. Repeat the measurement from
   step 6 with the same input and conditions.
4. Return to chat with the before and after results. Report any difference
   in output and say what remains unverified. Decide together whether to
   keep the change.
5. Go back to step 6 and reassess the updated code before choosing another
   optimization. Repeat until we agree the optimization work is complete.

Recommend stopping when we meet the performance target or when further
gains would make the code disproportionately harder to understand.

### 8. Organize the working blocks into classes and methods

Once the code works and the optimization loop is complete, present the proposed
structure in chat. Show the classes and their method signatures in reading order.
Map each proposed method to the existing block it would contain. Explain where
each class belongs and why any new file or folder is useful.

- Give each class a recognizable concept from the original idea. Its name
  should tell the reader what it represents.
- Group operations in a class when they share state or configuration. Keep
  independent calculations as functions. For example, the selection rule in
  step 4 can stand alone if it receives all its inputs as arguments.
- Give each method a name that explains its purpose in that concept. Reading
  the method signatures in order should tell the story of the class.
- Put the main operation first. Arrange supporting methods in the order the
  reader encounters them while following the main operation.
- Move the tested blocks into the agreed structure. Preserve their
  calculations and execution order. Do not rewrite the algorithm during cleanup.
- Split files only where responsibilities clearly differ. Keep related steps
  close enough that a reader can follow the example from the entry point.

Run the same checks again. The original example should still produce the same
result, and the reader should be able to recognize the steps of the script in
the final class and method names.

## Project instructions

Read the [shared agent rules](agents/AGENTS.md) and
[project context](agents/PROJECT_CONTEXT.md) before project work. For code
changes, follow the relevant [coding principles](agents/CODING_PRINCIPLES.md).
The main agent coordinates larger tasks, delegates independent work, and
assigns each file to one writer at a time.
