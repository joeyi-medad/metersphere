ARG BASE_IMAGE=metersphere/metersphere-ce-allinone:v3.6.11-lts
FROM ${BASE_IMAGE}

LABEL org.opencontainers.image.title="MeterSphere Custom Enterprise All-in-One" \
      org.opencontainers.image.description="MeterSphere v3.6.11-lts CE source build + patched general-xpack-impl + custom frontend bundle + plugins" \
      org.opencontainers.image.version="custom-3.6.11-lts" \
      com.metersphere.custom.build="true"

COPY app-overlay/ /metersphere/
COPY app-lib/ /metersphere/lib/
COPY general-xpack-impl-3.6.11-lts.jar /metersphere/lib/general-xpack-impl-3.6.11-lts.jar
COPY metadata/ /opt/metersphere/custom/metadata/
COPY plugins/ /opt/metersphere/custom/plugins/
RUN rm -rf /metersphere/static
COPY static/ /metersphere/static/
RUN rm -f /metersphere/static/index.html.gz && \
    test -f /metersphere/static/index.html && \
    ls -l /metersphere/static/index.html /metersphere/lib/metersphere-system-setting-3.6.11-lts.jar /metersphere/lib/general-xpack-impl-3.6.11-lts.jar
