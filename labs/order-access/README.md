# Who may release this order?

**LAB-011 · Identity architect · Synthetic Order-to-Cash exercise**

The Sales service can read R17. Its connection is trusted. The order
service accepts the signature on its access token. The token lists
both `orders.read` and `orders.release`. Sales requests a release.

**Predict before you run.** Would you send the order to the warehouse?
If you would refuse, name the first check that should stop the request.

## Try it in three minutes

Run from the repository root with Python 3.11 or newer. The main
exercise uses the standard library.

```sh
python3 tools/workbench.py demo access
python3 tools/workbench.py demo access --json
python3 -m unittest discover -s labs/order-access -v
```

For the interactive exercise, run `python3 tools/workbench.py cycle`,
open `.workbench/access.html` and choose a prediction. The page replays
the decisions and SQLite writes from the build. Each request starts with
a fresh order. The separate repeat uses the saved result.

1. Start with **Sales with both scopes**, **Release** and **R17**.
   Change only the action to **Read**. Which part of the policy changed?
2. Choose **Dispatch** and **Release**. Compare R17, R18 and R19.
   Which decision requires looking up the order?
3. Go back to R17. Compare **No client certificate** with **Sales with
   the Dispatch token**. In which case does the service get as far as
   checking the token?

## Draw the boundary before writing a rule

In the [Order-to-Cash model](../../reference-architectures/order-to-cash/README.md)
the ERP owns the sales order. This exercise proposes a small API at
that boundary. A release changes the local order record. A shipment
would require a later warehouse action.

```mermaid
flowchart LR
    subgraph Callers[Service clients]
        S[Sales]
        D[Dispatch]
    end
    subgraph Identity[Identity authority]
        I[OAuth authorization server]
    end
    subgraph Owner[Order service boundary]
        T[TLS endpoint]
        V[Check access token and binding]
        P[Check role, scope and site]
        R[(Orders)]
    end
    S -. Request a token .-> I
    D -. Request a token .-> I
    I -. Signed access token .-> S
    I -. Signed access token .-> D
    S -->|Mutual TLS| T
    D -->|Mutual TLS| T
    T -->|Peer certificate and token| V
    V -->|Verified client and scopes| P
    P -->|Release only when ready| R
```

The dotted exchange is an assumption. The optional check below supplies
signed tokens locally. No external authorization server is involved.

| Question | Who answers it? | Evidence in this example |
|---|---|---|
| Which service connected? | TLS endpoint | A verified client certificate mapped to Sales or Dispatch. The client also checks the server. |
| What did the issuer grant? | Authorization server | A signed access token intended for this API with a list of scopes. |
| Can this connection use that token? | Order service | The token names the enrolled certificate. Its client must match the verified peer. |
| May the caller change this order now? | Order owner | A role and site from the service directory plus the saved state at the time of the write. |

### Three terms, one request

**OAuth 2.0** sets the rules for obtaining and using an access token.
A scope describes a limit on the requested access. Here we assume
services act for themselves under a [client credentials grant](https://www.rfc-editor.org/rfc/rfc6749.html#section-4.4).
The model says nothing about a person behind Sales. The scope names are
local choices. See [RFC 6749, section 3.3](https://www.rfc-editor.org/rfc/rfc6749.html#section-3.3).

**JWT** is a format for claims. This lab uses a signed JWT access token.
The resource service verifies its type, signature, issuer, audience
and validity window before using the claims. An API can accept a different
token format under a different agreement. See [RFC 7519](https://www.rfc-editor.org/rfc/rfc7519.html)
and the [JWT access token profile, section 4](https://www.rfc-editor.org/rfc/rfc9068.html#section-4).

**Mutual TLS 1.3** authenticates both ends of this connection. A valid
Sales certificate proves that the peer controls the corresponding key.
The token includes a certificate fingerprint in `cnf.x5t#S256`. The
service compares the certificate named by the token with the one used
on this connection. This is a second check after the handshake. See
[TLS 1.3, section 4.4](https://www.rfc-editor.org/rfc/rfc8446.html#section-4.4),
[certificate-bound tokens](https://www.rfc-editor.org/rfc/rfc8705.html#section-3)
and [OAuth security practice](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.10).

## Compare your predictions

<details>
<summary>Reveal the policy and recorded outcomes</summary>

The order service assigns Sales the **Reader** role and Dispatch the
**Releaser** role. Each role has one action. Both belong to North. This
separation lets a dispatch service release a known order without reading
its full contents. These are teaching assumptions the order owner must
confirm for a real service.

| Caller and evidence | Action | Order | Observed decision |
|---|---|---|---|
| Sales with both scopes | Read | R17, North, ready | Allowed. Zero writes. |
| Sales with both scopes | Release | R17 | Reader role denied. |
| Dispatch with release scope | Read | R17 | Releaser role denied. |
| Dispatch with read scope only | Release | R17 | Required scope missing. |
| Dispatch with release scope | Release | R17 | Allowed. Saved one release. |
| Dispatch with release scope | Release | R18, South, ready | Site denied. |
| Dispatch with release scope | Release | R19, North, held | State denied. |
| No client certificate | Release | R17 | Handshake stopped. |
| Sales certificate and Dispatch token | Release | R17 | Binding failed. |

The [policy](lab.py) reports the first failed check. The operator can
see several reasons why the same request might fail. This internal
explanation is for teaching and would need a separate disclosure policy
before being returned to callers.

Across twelve scenarios, three orders and two actions, **one of 72 trials
saved a release**. The service checks site and ready state in the same
SQL update. After the database reopened, a repeat found R17 already
released and made zero new writes. The test checks one local state
transition. It cannot prove that an external warehouse acted once.

</details>

## Run a real handshake on this machine

The default exercise supplies verification outcomes as fixtures.
For the independent [transport check](verify.py), use a disposable
environment. The install may need a package download.

```sh
python3 -m venv .workbench/access-env
.workbench/access-env/bin/python -m pip install 'PyJWT==2.15.1' 'cryptography==51.0.1'
.workbench/access-env/bin/python labs/order-access/verify.py
```

The check creates a short-lived test authority, two client certificates,
a server certificate and a separate issuer signing key. It exchanges
signed tokens over private socket pairs with TLS 1.3. Each client has
one enrolled certificate. The service maps the peer fingerprint to that
directory, checks the token's fingerprint against the same directory
and requires both client identities to match.

**Observed locally** on Python 3.11 and 3.15, all 72 decisions and
the repeat agreed with the fixtures. The server refused a connection
without a client certificate. It rejected an expired token, another
audience, another issuer, an unknown signing key, the wrong token type
and a missing binding. A valid token on another enrolled client's
connection failed the binding check. The script prints decisions without
credentials. The temporary certificate files are removed.

The verifier uses pinned test keys and a narrow token profile. No
OAuth grant, public listener, gateway, key rotation, revocation, human
delegation, production policy engine or ERP connection was tested.

## Decision record · Where to enforce a release

**Proposed for this exercise.** The identity architect defines the
certificate and token checks. The order owner approves the role mapping,
site rules and permitted transitions. The service that owns the record
enforces those rules at the write.

| Alternative | When it fits | What to check |
|---|---|---|
| Keep manual release | Low volume and an existing approval desk | Who covers the queue and records the decision? |
| Use existing ERP permissions | Standard roles already cover action, site and hold state | Repeat the denied cases through the actual interface before adding a new policy. |
| Check only a scope at a gateway | An early filter for requests | Sales with both scopes would pass this filter. Where is the current order state enforced? |
| Check the order in its owning service | State can change after the token is issued | Keep role mappings current and protect the update against concurrent changes. |

**Reopen the decision** when a proxy terminates TLS, a service acts for
a person or certificate rotation allows two active certificates per client.
The current one-to-one directory assumption then needs review. Require
evidence of the identity handoff, a denial with zero changes and a
verified repeat before accepting a replacement.

## Teach it back

A gateway now ends the client TLS connection and opens a new connection
to the order service. Whose certificate will the service see? What proof
has to cross the new boundary?

<details>
<summary>One defensible answer</summary>

The service sees the gateway's certificate on the second connection.
The team must decide where the original certificate binding is verified
and how the service can trust that result. A caller-supplied name alone
leaves the decision unsupported.

</details>

Use [$access-policy-review](../../skills/access-policy-review/SKILL.md)
to apply the same questions to a refund or a warehouse exception.
