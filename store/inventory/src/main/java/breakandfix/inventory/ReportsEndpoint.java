package breakandfix.inventory;

import com.zaxxer.hikari.HikariDataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;
import javax.sql.DataSource;
import org.springframework.boot.actuate.endpoint.annotation.DeleteOperation;
import org.springframework.boot.actuate.endpoint.annotation.Endpoint;
import org.springframework.boot.actuate.endpoint.annotation.ReadOperation;
import org.springframework.boot.actuate.endpoint.annotation.WriteOperation;
import org.springframework.stereotype.Component;

/** Runs as many long queries at once as there are database connections. Reachable only on the internal port. */
@Component
@Endpoint(id = "reports")
class ReportsEndpoint {

    private static final int MAX_SECONDS = 600;

    private final DataSource connections;
    private final Set<PreparedStatement> running = ConcurrentHashMap.newKeySet();
    private volatile long endsAt = System.nanoTime();

    ReportsEndpoint(DataSource connections) {
        this.connections = connections;
    }

    @WriteOperation
    void start(int seconds) throws SQLException {
        endsAt = System.nanoTime() + TimeUnit.SECONDS.toNanos(Math.clamp(seconds, 1, MAX_SECONDS));
        int limit = connections.unwrap(HikariDataSource.class).getMaximumPoolSize();
        for (int number = 0; number < limit; number++) {
            Thread.ofPlatform().daemon().start(this::runLongQuery);
        }
    }

    // The database ends the query at the right time, also when nobody comes back to stop it.
    private void runLongQuery() {
        try (Connection connection = connections.getConnection();
                PreparedStatement query = connection.prepareStatement("SELECT pg_sleep(?)")) {
            running.add(query);
            try {
                query.setDouble(1, Math.max(0, (endsAt - System.nanoTime()) / 1e9));
                query.execute();
            } finally {
                running.remove(query);
            }
        } catch (SQLException e) {
            // Somebody ended the query or its connection, so it is over.
        }
    }

    @ReadOperation
    int running() {
        return running.size();
    }

    @DeleteOperation
    void stop() throws SQLException {
        endsAt = System.nanoTime();
        for (PreparedStatement query : running) {
            query.cancel();
        }
    }
}
