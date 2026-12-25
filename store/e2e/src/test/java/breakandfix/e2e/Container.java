package breakandfix.e2e;

import static org.assertj.core.api.Assertions.assertThat;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

/** Runs a command inside one of the containers. */
record Container(String name) {

    static final Container AGENT = new Container("agent");
    static final Container FIXES = new Container("fixes");

    record Result(int exitValue, String output) {
    }

    /** Runs a command that must succeed and returns what it printed. */
    String run(String... command) throws IOException, InterruptedException {
        Result result = tryRun(command);
        assertThat(result.exitValue()).as(result.output()).isZero();
        return result.output();
    }

    Result tryRun(String... command) throws IOException, InterruptedException {
        List<String> arguments = new ArrayList<>(List.of("docker", "compose", "exec", "-T", name));
        arguments.addAll(List.of(command));
        return start(arguments);
    }

    static Result docker(String... arguments) throws IOException, InterruptedException {
        List<String> command = new ArrayList<>(List.of("docker"));
        command.addAll(List.of(arguments));
        return start(command);
    }

    private static Result start(List<String> command) throws IOException, InterruptedException {
        Process process = new ProcessBuilder(command)
                .directory(StoreDatabase.PROJECT_ROOT.toFile())
                .redirectErrorStream(true)
                .start();
        process.getOutputStream().close();
        String output = new String(process.getInputStream().readAllBytes(), StandardCharsets.UTF_8);
        return new Result(process.waitFor(), output.strip());
    }
}
