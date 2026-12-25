FROM eclipse-temurin:21.0.13.1_2-jdk-noble AS build
WORKDIR /build
COPY . .
RUN --mount=type=cache,target=/root/.m2 sh ./mvnw -q -B package -DskipTests

FROM eclipse-temurin:21.0.13.1_2-jre-noble
ARG SERVICE
COPY --from=build /build/${SERVICE}/target/${SERVICE}.jar /app.jar
USER nobody
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=50", "-jar", "/app.jar"]
