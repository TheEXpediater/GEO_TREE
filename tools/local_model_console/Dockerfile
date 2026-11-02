FROM gradle:8.10.2-jdk17

ARG ANDROID_COMMANDLINE_TOOLS=15859902
ARG ANDROID_COMMANDLINE_TOOLS_SHA256=4e4c464f145a7512b57d088ac6c278c03c9eea610886b35a5e0804e74eedf583

ENV ANDROID_HOME=/opt/android-sdk \
    ANDROID_SDK_ROOT=/opt/android-sdk \
    PATH=/opt/android-sdk/platform-tools:/opt/android-sdk/cmdline-tools/latest/bin:$PATH \
    MODEL_DATA_DIR=/model_data \
    SOURCE_DIR=/source

USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl unzip python3 \
    && rm -rf /var/lib/apt/lists/* \
    && mkdir -p /opt/android-sdk/cmdline-tools/latest /opt/builder /model_data /source \
    && curl -fsSL "https://dl.google.com/android/repository/commandlinetools-linux-${ANDROID_COMMANDLINE_TOOLS}_latest.zip" -o /tmp/android-tools.zip \
    && echo "${ANDROID_COMMANDLINE_TOOLS_SHA256}  /tmp/android-tools.zip" | sha256sum -c - \
    && unzip -q /tmp/android-tools.zip -d /tmp/android-tools \
    && cp -a /tmp/android-tools/cmdline-tools/. /opt/android-sdk/cmdline-tools/latest/ \
    && rm -rf /tmp/android-tools /tmp/android-tools.zip \
    && yes | sdkmanager --licenses >/dev/null 2>&1 \
    && sdkmanager --install "platform-tools" "platforms;android-35" "build-tools;35.0.0" >/dev/null

COPY tools/local_model_console/apk_builder.py /opt/builder/apk_builder.py
COPY tools/local_model_console/RewriteSigning.java /opt/builder/RewriteSigning.java
RUN javac -d /opt/builder /opt/builder/RewriteSigning.java

EXPOSE 8020
CMD ["python3", "/opt/builder/apk_builder.py"]
