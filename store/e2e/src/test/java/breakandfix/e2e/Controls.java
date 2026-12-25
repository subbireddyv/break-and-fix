package breakandfix.e2e;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

/** Runs the faults command inside the controls container. */
final class Controls {

    record Result(int exitValue, String output) {
    }

    private Controls() {
    }

    /** Runs a command that must succeed and returns what it printed. */
    static String faults(String... arguments) throws IOException, InterruptedException {
        Result result = tryFaults(arguments);
        assertThat(result.exitValue()).as(result.output()).isZero();
        return result.output();
    }

    static Result tryFaults(String... arguments) throws IOException, InterruptedException {
        List<String> command = new ArrayList<>(List.of("docker", "compose", "exec", "-T", "controls", "faults"));
        command.addAll(List.of(arguments));
        Process process = new ProcessBuilder(command)
                .directory(StoreDatabase.PROJECT_ROOT.toFile())
                .redirectErrorStream(true)
                .start();
        String output = new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
        return new Result(process.waitFor(), output.strip());
    }
}
