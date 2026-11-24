# Agent environment for ForgeBench task petclinic__F-919c01ccc4__csv-export (generated; see README.md).
# Dependency recipe validated by ForgeBench, base images pinned by digest:
FROM maven:3.9-eclipse-temurin-17@sha256:1a352420f7aba21f5ad08df31bab55f74c013fb491f1ae8ab1dd7ff9ed698584
WORKDIR /seed
COPY deps/src/ .
RUN chmod +x mvnw && ./mvnw -B -ntp -Djacoco.skip=true -Dmaven.gitcommitid.skip=true -Dtest=ValidatorTests verify
RUN ./mvnw -B -ntp -o -q -Djacoco.skip=true -Dmaven.gitcommitid.skip=true -Dtest=ValidatorTests test && rm -rf /seed

# Task layer: the repository at the starting commit, owned by a non-root user.
RUN chmod 755 /root && chmod -R a+rwX /root/.m2
ENV MAVEN_USER_HOME=/root/.m2 MAVEN_OPTS=-Dmaven.repo.local=/root/.m2/repository
RUN useradd --create-home --shell /bin/bash agent && install -d -o agent -g agent /app
ENV CI=1
WORKDIR /app
COPY --chown=agent:agent app/ /app/
