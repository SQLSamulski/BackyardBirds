# Deployment postponed until M7

Do not deploy the initial scaffold. Later add a tested Dockerfile, non-secret compose example, health check, pinned base image, persistent appdata mounts and rollback procedure.

Avoid directly editing the existing BirdNET-Go or Home Assistant containers. Do not embed secrets in images, compose examples, or build args.
