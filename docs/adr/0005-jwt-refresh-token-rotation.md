# ADR-0005: JWT Access Tokens with Rotating Refresh Tokens

## Status
Accepted

## Context
SaaS users need stateless API authentication suitable for horizontal API scaling, with session revocation on logout.

## Decision
Issue **15-minute HS256 JWT** access tokens and **opaque refresh tokens** stored hashed in PostgreSQL with family-based rotation and reuse detection.

## Consequences
**Positive:** Stateless verification; refresh rotation limits stolen-token window.  
**Negative:** Refresh token storage required; RS256/KMS recommended before production GA.

## Alternatives Considered
- **Session cookies only:** Rejected — complicates mobile/API clients later.

## Future Extension
OAuth2/OIDC providers; RS256 signing via secrets manager; device-bound refresh tokens.
