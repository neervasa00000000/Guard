# Bound for minimum-class-size padding

The published value is the class index. For a fixed anchor, that index is a deterministic function of the name. The attacker knows the class each name would fall in and the surname prior.

Let K be the class of a name drawn from the prior. Because K is a function of the name, the mutual information equals the entropy of the class:

I(name; K) = H(K) − H(K | name) = H(K).

The same quantity is the prior entropy of the name minus the entropy left after the class is known. The pointwise leak of a person in class c is −log2 P(K = c).

## Claim A

Suppose every class has prior mass at least tau, with 0 < tau ≤ 1.

1. For every person, −log2 P(class) ≤ log2(1 / tau). A smaller class mass would make a larger pointwise leak, and no class is allowed to be smaller than tau.
2. Class masses are at least tau and sum to 1, so there are at most 1 / tau classes. Therefore H(K) = −Σ P(c) log2 P(c) ≤ log2(1 / tau). The maximum is the uniform distribution on as many classes as the mass floor allows; any class heavier than tau only lowers the entropy.

The greedy rule walks names from narrow to wide and closes a class when its mass reaches tau. The last class can be shorter than tau. That leftover is merged into the previous class. After the merge, every class still has mass at least tau. A name whose own prior is already at least tau may sit alone; the bound allows that, because its pointwise leak is still at most log2(1 / tau).

## Claim B

After the class is seen, the posterior of the true name is p_i / P(class(i)).

If the class holds at least k names, then P(class) ≥ k × (smallest prior inside that class), so the posterior is at most p_i / (k × that smallest prior). This can be larger than 1 / k, because the true name can be more common than the rarest name in its class. No stronger uniform bound, such as “the posterior is at most 1 / k,” follows from the class size alone.

## Claim C

Claims A and B are for one release, when the attacker sees only the class index from the anchor the classes were built for. Independent later releases use a new anchor. Those releases can shrink the candidate set further. The bound is not a statement about repeated releases. Repeated releases are measured separately, not assumed.
