# 3. Development policy until Spec 1.0

These rules apply until *FAIRmorph Specification 1.0* is released. They govern how FAIRmorph is built, not what it does.

## 3.1 Vertical slices, not a finished product

1. Before Spec 1.0, FAIRmorph is developed as a **vertical proof of concept**: narrow paths that run end to end and demonstrate the invariants of [chapter 2](02-principles.md) with tests.
2. A feature MAY be built as a vertical slice before it is complete. It MUST NOT be presented as production-ready.
3. Breadth may remain open – additional profiles, formats, UI workflows, scale and operational hardening. What is open MUST be stated as open (*Partial* or *Planned*).

## 3.2 No backward compatibility, only forward consistency

1. Before Spec 1.0 there is no obligation to read or migrate earlier project files, catalogue states, RUN formats, contracts, CLI commands or APIs. Older experimental artefacts MAY be rejected as incompatible.
2. Every change MUST be forward-consistent: code, contracts, tests, fixtures, examples and documentation are updated together in the same change.
3. Original source objects and completed RUN evidence MUST NOT be overwritten or reinterpreted silently, even when the format that produced them is retired.
4. A compatibility and migration policy is defined with Spec 1.0.

## 3.3 Definition of done

A change is done when:

1. it names the invariants it touches and the boundaries of its slice;
2. its inputs, decisions, rules and outputs can be verified through recorded hashes and revisions;
3. positive and negative tests pass, including the distinction between missing values and zero where relevant;
4. CI passes on Linux and Windows;
5. documentation and README status reflect the result, including what is deliberately not covered.

Spec v0.1 is reached when the demonstrator path of [1.4](01-overview.md#14-scope) meets these criteria end to end.

## 3.4 Evidence

1. Every public claim about a capability MUST be backed by a test or a reproducible validation and MUST use the status vocabulary of [1.6](01-overview.md#16-conventions).
2. A test count or CI result refers to one commit. It MUST NOT be presented as evidence for a different commit.
3. Validations on real datasets pin the exact Engine commit and dataset revision they test.
