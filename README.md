# 🧙‍♂️ keycloak-whisperer

[![Kubernetes](https://img.shields.io/badge/kubernetes-%23326ce5.svg?style=flat&logo=kubernetes&logoColor=white)](https://kubernetes.io)
[![Python](https://img.shields.io/badge/python-3670A0?style=flat&logo=python&logoColor=ffdd54)](https://www.python.org)
[![GitLab](https://img.shields.io/badge/gitlab-%23181717.svg?style=flat&logo=gitlab&logoColor=white)](https://about.gitlab.com)
[![Keycloak](https://img.shields.io/badge/Keycloak-9CF?style=flat&logo=keycloak&logoColor=white)](https://www.keycloak.org)

An automated, decoupled **API Reconciliation Loop** engineered to bridge the identity and access management (IAM) gap between Keycloak security groups and project-level GitLab permissions.

---

## 📖 The Backstory & Challenge

When integrating Keycloak Single Sign-On (SSO) with a Kubernetes-hosted GitLab EE environment over OpenID Connect (OIDC), a hardcoded native platform limitation presents itself: **GitLab natively lacks the ability to map Identity Provider (IdP) security groups directly to specific project structures over OIDC.** While frontend authentication works seamlessly, users logging in for the first time are provisioned with completely blank dashboards. `keycloak-whisperer` eliminates manual administration tickets by acting as an invisible, automated background sync engine that continually enforces the targeted access control matrix directly via backend API loops.

---

## 🏗️ System Architecture

The system relies on a clean separation between frontend authentication and background authorization:
1. **Frontend Login (OIDC):** Users authenticate via Keycloak. GitLab natively intercepts the token and provisions a blank database user profile on their initial sign-in.
2. **Backend Reconciliation (The API Bridge):** `keycloak-whisperer` wakes up every 5 minutes as a lightweight Kubernetes `CronJob`. It queries the Keycloak Admin API to fetch the current source of truth for group memberships, maps the Active Directory usernames to internal GitLab IDs, and pushes the permissions directly into target GitLab projects via the REST API.

---

## 📁 Repository Structure

This repository is fully packaged as an idiomatic Helm chart, separating application logic completely from environment parameters.

```text
keycloak-whisperer/
├── Chart.yaml             # Helm chart metadata
├── values.yaml            # Environment configurations & registry settings
├── sync.py                # Pure, dependency-free Python 3 reconciliation script
└── templates/
    ├── configmap.yaml     # Dynamically mounts sync.py using .Files.Get
    ├── secret.yaml        # Generates Opaque K8s secrets from plaintext entries
    ├── cronjob.yaml       # Recurring 5-minute orchestration worker
    └── sync-job.yaml      # Post-install/upgrade Helm hook for instant manual execution