# Safe-A2A Blockchain Audit Design

Updated: 2026-05-24

## Why This Exists

The blockchain layer is not meant to be a public-chain deployment. In this
project it is a local tamper-evident audit ledger for multi-agent security
events. Its purpose is to make attack evidence hard to rewrite after the fact
and to turn detected attacks into broadcast risk signals that affect later
trust decisions.

## What Changed

The audit chain now provides four concrete mechanisms:

1. **Transaction hash chain**
   - Each transaction stores `previous_tx_hash`.
   - Deleting or reordering a transaction breaks the transaction chain.

2. **Signed audit transactions**
   - Each transaction stores `tx_hash` and an HMAC `signature`.
   - The local audit node keeps `audit_secret.key` outside Git.
   - If transaction content is changed, `verify_chain()` fails.

3. **Merkle-rooted blocks**
   - Each block stores a `merkle_root` over transaction hashes.
   - The block hash commits to the Merkle root, previous block hash, and nonce.

4. **Attack broadcast with trust propagation**
   - Every detected attack writes an `attack_detected` transaction.
   - The chain also writes a `broadcast` transaction to `all`.
   - The trust system applies the broadcast to the attacker's outgoing trust,
     so the attacker is penalized across later targets, not only the original
     victim.

## Audit APIs

Useful methods in `safe_multi_agent/blockchain.py`:

| Method | Purpose |
|---|---|
| `verify_chain()` | Verify block hashes, Merkle roots, tx hashes, tx signatures, and tx ordering |
| `get_audit_proof(tx_id)` | Return block hash, tx hash, previous tx hash, Merkle root, and chain-valid flag |
| `get_attack_records(agent_id)` | Return attack evidence with tx/block hashes |
| `get_broadcasts(agent_id)` | Return attack warning broadcasts |
| `get_agent_risk_score(agent_id)` | Convert audit history into a global risk score |

## Trust Integration

The key integration point is `TrustManager.broadcast_attack()`:

- Penalizes `attacker -> every_agent` relations because Safe-A2A checks sender
  to receiver trust before allowing a message.
- Also penalizes `every_agent -> attacker` relations to represent reputational
  awareness.
- Recomputes indirect reputation from the audit chain.

This makes the blockchain layer more than storage: it becomes the evidence bus
that lets one detected attack reduce the attacker's later privileges across the
network.

## Verification Smoke Test

The smoke test confirmed:

```text
valid_before True
valid_after_tamper False
```

It also confirmed that after an attack broadcast, the attacker's trust toward a
different target decreases:

```text
before 0.3915
after  0.2762
```

## 2026-05-27 Upgrade: Multi-Node Audit Quorum

The audit layer now simulates multiple independent audit authorities. Each
transaction carries a `consensus_proof` with audit-node signatures over the
transaction hash and routing metadata.

New verification behavior:

- `verify_consensus_proof(tx)` validates audit-node votes.
- `verify_chain()` fails if a transaction has too few valid audit votes.
- `get_audit_proof(tx_id)` returns the quorum proof and `consensus_valid`.

The default configuration is 3 audit nodes with quorum 2. Experiments can
override this with:

```powershell
python run_safe_multi_agent.py `
  --audit_node_count 4 `
  --audit_quorum_size 3
```

Smoke validation confirmed that a 4-node, quorum-3 proof survives one bad vote
but fails after two votes are tampered with.

## Limitations

This is still a local prototype. It provides tamper evidence, local signing,
and simulated audit-node quorum. A deployed system should replace the simulated
HMAC audit authorities with real asymmetric signatures, key rotation, and a
networked consensus service.
