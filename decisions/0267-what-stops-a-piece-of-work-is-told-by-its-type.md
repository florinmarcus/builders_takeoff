# 0267. What stops a piece of work is told by its type, caught at three places, and always logged

Date: 2027-01-01. Status: **accepted** (the architect, 1 Jan 2027, on #585 and #594; asked for by Florin that day: "our exception propagation is not good enough", and "propagate the root cause exceptions properly, so they end up in the log no matter what"). Item W1.567.

## Context

A step of the reading is a process of its own. Whether it stopped by plan or by a fault of ours was told by looking for the word "Traceback" in what it printed. One last line of text went up; where it was stayed in a file nobody was told of. A fault
in what the run does for a floor stopped every floor. Of two floors that broke at once the second was told nowhere.

## Decision

- Three kinds, each a type: the drawing is not one we can read; the model, an answer or a check said no; all the rest is ours, a floor too heavy for the tool too.
- An error passes every layer. Three tops catch: of a step, of a floor, of the run. Each writes the run's one log first.
- A fault costs the floor it is at. A fault in the sums stops the run.
- The log is a file in the run's folder. No library and no service.

How it is done: [faults.md](../architecture/design/faults.md).

## Weighed, and not taken

- **A guard in every function, or a second try**: it hides the fault.
- **Guessing which floor a fault in the sums belongs to**: each floor is laid down alone first, which costs that time twice.

## Price

Each floor is laid down once more. A step starts through another file.
