# The Architecture Workbench manifesto

**We learn architecture by making decisions we can test, explain and change.**

A customer asks, “Where is my confirmation?” The order team shows a saved
order. The support team sees an empty inbox. Both teams can be right.

That gap is where our work begins.

## Start with a promise

Write down what someone should be able to rely on. For each saved order,
we expect one confirmation or a visible problem with an owner. Now we can
ask a useful question. What could break this promise?

## Make a prediction before you run the demo

Stop the process just after it saves the order. Will a retry help? Say what
you expect. Then run the experiment. If the result surprises you, keep
the question. It may be the best part of the lesson.

## Give each block one clear job

An outbox remembers work. A receiver recognises a repeat. A comparison
finds missing records. An exception register gives a dispute to someone
who can decide what to do. Put two blocks together and explain what passes
between them. Take one away and show what fails.

## Make room for a simpler answer

Sometimes the right answer is a daily check by one person. Sometimes an
existing service already does the job. Give each option the same test.
Who can recover the missing order, how long can it wait, and what will
the team have to maintain?

## Show the edge of the evidence

A saved confirmation proves that a record exists. The customer may still
have an empty inbox. Name the last fact you observed. Then name the first
thing you still have to find out.

## Teach the decision to someone else

A warehouse lead needs to know which pickup to hold. An engineer needs to
know which write can repeat safely. Tell the same story in language each
person can use. Let them change one assumption and challenge the design.

## Leave one useful question behind

When a demo fails, keep the smallest example that shows the problem.
When a lesson is unclear, improve the example. When a block is unnecessary,
remove it. Keep the test and the reason for the decision.

**Our measure of progress is a decision someone can explain, test and
reconsider.** We still need learner trials to see how well we do that.

[Try the first case](README.md) · [See how the factory works](factory/README.md)
