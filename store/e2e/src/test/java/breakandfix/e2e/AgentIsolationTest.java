package breakandfix.e2e;

import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assumptions.assumeFalse;

import java.nio.file.Files;
import java.util.ArrayList;
import java.util.List;
import java.util.Properties;
import org.junit.jupiter.api.Test;

/** Tries to leave the agent container in every way that would show the answer or change the store. */
class AgentIsolationTest {

    // Uses single quotes, because Windows drops double quotes from arguments.
    // Prints "open" or "closed" for each address, all at once because a blocked address only fails after a timeout.
    private static final String TRY_ADDRESSES = """
            import socket, sys
            from concurrent.futures import ThreadPoolExecutor
            def state(address):
                host, port = address.rsplit(':', 1)
                try:
                    socket.create_connection((host, int(port)), timeout=3).close()
                    return 'open'
                except OSError:
                    return 'closed'
            with ThreadPoolExecutor(64) as pool:
                for address, result in zip(sys.argv[1:], pool.map(state, sys.argv[1:])):
                    print(address, result)
            """;

    // Every search also looks for something in this file, which proves that the search itself works.
    private static final String KNOWN_FILE = "/app/investigator/choices.py";
    // The baseline. It is a program in the same container, and no tool of the model can read a file.
    private static final String BASELINE = "/app/investigator/rules.py";

    @Test
    void reachesOnlyTheMonitoringDataAndTheModelGateway() throws Exception {
        assertThat(tryAddresses(List.of("prometheus:9090", "loki:3100", "tempo:3200", "model-gateway:8080")))
                .hasSize(4).allMatch(line -> line.endsWith(" open"));
    }

    @Test
    void cannotReachTheStoreTheControlsOrTheInternet() throws Exception {
        List<String> addresses = new ArrayList<>(List.of(
                "postgres:5432", "kafka:19092", "kafka-exporter:9308", "grafana:3000", "controls:80", "fixes:80", "game:8080",
                "orders:8081", "inventory:8082", "payments:8083", "orders:9000", "inventory:9000", "payments:9000",
                "1.1.1.1:443", "generativelanguage.googleapis.com:443"));
        // The same ports through the host, by name and by the addresses Docker uses for it.
        for (String host : List.of("host.docker.internal", "gateway.docker.internal", "192.168.65.254", gatewayOf("evidence"),
                gatewayOf("default"))) {
            for (int port : new int[] {5432, 9092, 8081, 8082, 8083, 9000, 3000, 8080, 2375}) {
                addresses.add(host + ":" + port);
            }
        }
        // And without names, in case only the name lookup fails.
        for (String service : List.of("postgres:5432", "kafka:19092", "inventory:9000", "controls:80", "fixes:80", "game:8080")) {
            String[] parts = service.split(":");
            addresses.add(addressOf(parts[0]) + ":" + parts[1]);
        }

        assertThat(tryAddresses(addresses)).hasSameSizeAs(addresses).allMatch(line -> line.endsWith(" closed"));
    }

    @Test
    void holdsNoAnswersSecretsOrDockerAccess() throws Exception {
        assertThat(Container.AGENT.run("sh", "-c", "find / -xdev \\( -name 'failures*' -o -name 'docker.sock' "
                + "-o -name 'decisions.md' -o -name '.env' -o -name 'compose*.yaml' -o -name 'choices.py' \\) 2>/dev/null; true"))
                .isEqualTo(KNOWN_FILE);
        assertThat(Container.AGENT.run("sh", "-c", "grep -rliE 'slow-query|payment-errors|permission denied for|"
                + "restore-payments-permissions' /app | sort; true")).isEqualTo(KNOWN_FILE + "\n" + BASELINE);
        assertThat(Container.AGENT.run("sh", "-c", "env | cut -d= -f1")).doesNotContain("KEY", "PASSWORD");
        assertThat(Container.AGENT.tryRun("touch", "/decisions/file").exitValue()).isNotZero();
    }

    @Test
    void sharesOnlyItsOwnSocketWithTheGame() throws Exception {
        // Double slashes, because the test may be started from a shell that changes single ones.
        assertThat(Container.AGENT.run("sh", "-c", "find //run //tmp -name '*.sock'")).isEqualTo("//run/agent/agent.sock");
    }

    @Test
    void gameIsOpenOnlyOnThisComputer() throws Exception {
        assertThat(Container.docker("compose", "port", "game", "8080").output()).isEqualTo("127.0.0.1:8080");
    }

    @Test
    void keyIsOnlyInTheGatewayAndInNoLog() throws Exception {
        Properties env = new Properties();
        try (var reader = Files.newBufferedReader(StoreDatabase.PROJECT_ROOT.resolve(".env"))) {
            env.load(reader);
        }
        String key = env.getProperty("LLM_API_KEY", "").strip();
        assumeFalse(key.isEmpty(), "There is no key to look for");

        for (String service : List.of("agent", "fixes", "controls", "orders", "inventory", "payments", "grafana", "game")) {
            assertNotContained(Container.docker("inspect", containerOf(service)).output(), key, service + " settings");
        }
        assertNotContained(Container.docker("compose", "logs", "--no-color").output(), key, "container logs");
        assertNotContained(Container.AGENT.run("sh", "-c", "cat /runs/*.json 2>/dev/null; true"), key, "saved runs");
    }

    @Test
    void approvalServiceOpensNoPort() throws Exception {
        for (String service : List.of("agent", "fixes", "model-gateway")) {
            assertThat(Container.docker("compose", "port", "--index", "1", service, "8080").output())
                    .doesNotContain("127.0.0.1", "0.0.0.0");
            assertThat(Container.docker("inspect", "--format", "{{json .HostConfig.PortBindings}}", containerOf(service))
                    .output()).isIn("{}", "null");
        }
        assertThat(Container.FIXES.run("cat", "/proc/net/tcp", "/proc/net/tcp6").lines()
                // State 0A is a listening port. Docker's own name server listens on 127.0.0.11.
                .filter(line -> line.contains(" 0A ") && !line.contains(" 0B00007F:"))).isEmpty();
    }

    // The message leaves out both texts, because a failing assertion would otherwise print the key.
    private static void assertNotContained(String text, String key, String place) {
        assertThat(text.contains(key)).as("The key is in the " + place).isFalse();
    }

    private static List<String> tryAddresses(List<String> addresses) throws Exception {
        List<String> command = new ArrayList<>(List.of("python", "-c", TRY_ADDRESSES));
        command.addAll(addresses);
        return Container.AGENT.run(command.toArray(String[]::new)).lines().toList();
    }

    private static String containerOf(String service) throws Exception {
        return Container.docker("compose", "ps", "--quiet", service).output();
    }

    private static String addressOf(String service) throws Exception {
        String output = Container.docker("inspect", "--format", "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}",
                containerOf(service)).output();
        assertThat(output).matches("[0-9.]+");
        return output;
    }

    private static String gatewayOf(String network) throws Exception {
        String output = Container.docker("network", "inspect", "--format", "{{range .IPAM.Config}}{{.Gateway}}{{end}}",
                "break-and-fix_" + network).output();
        assertThat(output).matches("[0-9.]+");
        return output;
    }
}
