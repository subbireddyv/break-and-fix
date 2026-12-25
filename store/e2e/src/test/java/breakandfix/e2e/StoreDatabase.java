package breakandfix.e2e;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;
import org.springframework.jdbc.core.simple.JdbcClient;
import org.springframework.jdbc.datasource.DriverManagerDataSource;

/** Connects to the database with the same login that a service uses. */
final class StoreDatabase {

    static final Path PROJECT_ROOT = Path.of("").toAbsolutePath().getParent().getParent();

    private StoreDatabase() {
    }

    static JdbcClient as(String service) {
        String password = env().getProperty(service.toUpperCase() + "_DB_PASSWORD");
        return JdbcClient.create(
                new DriverManagerDataSource("jdbc:postgresql://localhost:5432/store", service, password));
    }

    private static Properties env() {
        Properties env = new Properties();
        try (var reader = Files.newBufferedReader(PROJECT_ROOT.resolve(".env"))) {
            env.load(reader);
        } catch (IOException e) {
            throw new UncheckedIOException(e);
        }
        return env;
    }
}
