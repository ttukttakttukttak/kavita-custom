FROM --platform=$BUILDPLATFORM mcr.microsoft.com/dotnet/sdk:10.0 AS builder

ARG KAVITA_TAG=v0.9.2

RUN git clone --depth 1 --branch ${KAVITA_TAG} https://github.com/Kareadita/Kavita.git /src

WORKDIR /src
COPY patches/skip-chapter-covers.patch /tmp/skip-chapter-covers.patch
COPY patches/epub-filename-vol-chap.patch /tmp/epub-filename-vol-chap.patch
RUN git apply --ignore-space-change --ignore-whitespace --check /tmp/skip-chapter-covers.patch \
 && git apply --ignore-space-change --ignore-whitespace /tmp/skip-chapter-covers.patch \
 && git apply --ignore-space-change --ignore-whitespace --check /tmp/epub-filename-vol-chap.patch \
 && git apply --ignore-space-change --ignore-whitespace /tmp/epub-filename-vol-chap.patch

RUN dotnet build Kavita.Services/Kavita.Services.csproj -c Release -o /out

FROM jvmilazz0/kavita@sha256:699638256eaf484bb634deb9a68dbf93b9aeb77562bfe2f90c9b57dbdfff2571

COPY --from=builder /out/Kavita.Services.dll /kavita/Kavita.Services.dll
COPY --from=builder /out/Kavita.Services.pdb /kavita/Kavita.Services.pdb

COPY wwwroot/custom-chapter-list.css /kavita/wwwroot/custom-chapter-list.css
RUN sed -i 's|</head>|<link rel="stylesheet" href="custom-chapter-list.css?v=1"></head>|' /kavita/wwwroot/index.html \
 && grep -q 'custom-chapter-list.css' /kavita/wwwroot/index.html

ENV KAVITA_SKIP_CHAPTER_COVERS=true
ENV KAVITA_EPUB_FILENAME_VOL_CHAP=true

LABEL org.opencontainers.image.description="Kavita v0.9.2 custom build - skip non-representative chapter cover generation and prefer EPUB filename volume/chapter parsing"
LABEL org.opencontainers.image.licenses="GPL-3.0-only"
