FROM registry.access.redhat.com/ubi9/ubi-minimal@sha256:1d62b1883cb801db5602de69e125bc565651709dd454556f13a722b731445820 as prod
COPY LICENSE /licenses/LICENSE
USER 1001

FROM registry.access.redhat.com/ubi9/ubi-minimal@sha256:1d62b1883cb801db5602de69e125bc565651709dd454556f13a722b731445820 as test
USER 1001
COPY --from=prod /licenses/LICENSE /licenses/LICENSE

LABEL description="Test"
LABEL io.k8s.description="Test"
LABEL io.k8s.display-name="Test"
LABEL io.openshift.tags="Test"
LABEL summary="Test"
LABEL com.redhat.component="Test"
LABEL name="Test"
