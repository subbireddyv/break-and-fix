FROM eclipse-temurin:21.0.13.1_2-jdk-noble AS build
WORKDIR /build
COPY . .
RUN --mount=type=cache,target=/root/.m2 sh ./mvnw -q -B package -DskipTests

FROM eclipse-temurin:21.0.13.1_2-jre-noble
ARG SERVICE
COPY --from=build /build/${SERVICE}/target/${SERVICE}.jar /app.jar
USER nobody
# The services need about 50 MB of heap. The limit leaves room for the memory that Java uses outside the heap, so that
# a full heap cannot push the container over its own limit.
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=30", "-jar", "/app.jar"]
