package breakandfix.e2e;

import java.io.IOException;
import java.util.ArrayList;
import java.util.List;

/** Runs the faults command inside the controls container. */
final class Controls {

    private static final Container CONTAINER = new Container("controls");

    private Controls() {
    }

    /** Runs a command that must succeed and returns what it printed. */
    static String faults(String... arguments) throws IOException, InterruptedException {
        return CONTAINER.run(command(arguments));
    }

    static Container.Result tryFaults(String... arguments) throws IOException, InterruptedException {
        return CONTAINER.tryRun(command(arguments));
    }

    private static String[] command(String... arguments) {
        List<String> command = new ArrayList<>(List.of("faults"));
        command.addAll(List.of(arguments));
        return command.toArray(String[]::new);
    }
}
