# Verifier environment for ForgeBench task petclinic__F-919c01ccc4__csv-export (generated; see README.md).
# Same validated dependency recipe as the agent image. Harbor 0.27 treats a tests/Dockerfile as bundling
# the tests: the grading files are baked into this image (never into the agent's), and the agent's /app
# arrives as an artifact after the agent has finished.
FROM maven:3.9-eclipse-temurin-17@sha256:1a352420f7aba21f5ad08df31bab55f74c013fb491f1ae8ab1dd7ff9ed698584
WORKDIR /seed
COPY deps/src/ .
RUN chmod +x mvnw && ./mvnw -B -ntp -Djacoco.skip=true -Dmaven.gitcommitid.skip=true -Dtest=ValidatorTests verify
RUN ./mvnw -B -ntp -o -q -Djacoco.skip=true -Dmaven.gitcommitid.skip=true -Dtest=ValidatorTests test && rm -rf /seed
ENV CI=1 PYTHONDONTWRITEBYTECODE=1
COPY test.sh /tests/test.sh
COPY forgebench/ /tests/forgebench/
RUN chmod 755 /tests/test.sh
WORKDIR /app
