# Fictional domain: Velmora Cooperative

Everything in this domain is newly authored synthetic material. Velmora is an
imaginary cooperative; LumenKit is its imaginary learning and tool benefit. The
names are design labels, not claims about any real organization or trademark.
There are no medical procedures, diagnoses, health records or real beneficiaries.

## Benefit vocabulary

The plans are Sprout and Canopy. A member submits an expense record (primary
receipt), optionally linked to an attendance record, tool-use statement or
adaptation note (support). Providers use synthetic IDs such as CF-VENDOR-ORBIT.
The currency is XCU, a fictional accounting unit with two decimal places. It is
not convertible to a real currency in this project.

| Benefit code | Meaning | Base per-item cap in XCU | Plan scope |
| --- | --- | --- | --- |
| CF-LEARN | Attended practical learning session | 137.25 | Both |
| CF-TOOL | Reusable workshop tool purchase | 286.35 | Both |
| CF-ADAPT | Workbench adaptation service | 418.65 | Canopy |

Sprout copay is 0.13 and Canopy copay is 0.07. Base annual allowances are
1743.85 and 2967.45 XCU respectively. These invented values use no inherited
unit tables or procedure taxonomies. All policy time starts at 2032-02-17;
later changes are specified in the corpus plan. Before that date, no policy is
in force, so the engine must not invent coverage.

## Identity and documents

Synthetic member IDs are CF-MEMBER-<label>. Display names explicitly begin with
"Synthetic Member" and are not asserted to represent people. A primary receipt
contains member ID and name, provider ID, unique receipt ID, service event ID,
service date, issue date, one benefit code, positive paid amount and XCU currency.
P1 deliberately limits claims to one receipt line. Multi-line allocation is a
future extension, not hidden behavior.

Support includes its own document ID, member ID, primary receipt ID, service event
ID, issue date and the typed fact it attests. CF-LEARN needs an attendance record;
CF-TOOL needs the temporally applicable support form; CF-ADAPT needs a workbench
adaptation note. These are non-clinical records. Missing support is pending, not
denied. Ambiguous identity or document linking prevents fact promotion.

## Invented decision semantics

An expense is eligible only when the member was active on the service date, the
plan covers the benefit, the evidence is complete and no explicit exclusion
applies. Resale purchases and recurring entertainment subscriptions are excluded.
Unsupported categories require clarification or review; they do not silently
become exclusions. CF-ADAPT expenses above 613.45 XCU require human review.

Let A be the validated paid amount, P the effective per-item cap, c the effective
copay, L the annual allowance and H complete settled usage plus active reservations
excluding this claim. Calculate B=min(A,P), N=B*(1-c), R=max(0,L-H),
and result=round_half_even(min(N,R), 0.01). Inputs are decimal strings, not floats.
Annual usage is assigned to the UTC calendar year of the service date and counts
reimbursed units, not billed units. Reversed items do not count. Active reservations
and settled entries are deduplicated by claim reference. Never round intermediate
values. The ledger and caps are already quantized to two decimal places.

APPROVED means the benefit formula is satisfied without a per-item or annual cap
reduction; normal copay alone does not imply LIMITED. LIMITED means a positive
result constrained by either cap. Exhausted annual allowance is a verified denial
with a cited rule and no payable amount. Ineligibility due to plan, membership or
exclusion likewise requires proof. Pending and review are not final decisions.

Authored arithmetic example: a CF-LEARN receipt for 129.65 XCU under base Sprout
rules and empty history produces 112.7955 before rounding and 112.80 XCU payable.
This is a design oracle, not an observed benchmark result.
