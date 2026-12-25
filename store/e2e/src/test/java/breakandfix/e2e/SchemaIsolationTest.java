package breakandfix.e2e;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.jdbc.core.simple.JdbcClient;

class SchemaIsolationTest {

    @ParameterizedTest
    @CsvSource({
        "orders,    orders.orders,      inventory.stock,  payments.payments",
        "inventory, inventory.stock,    orders.orders,    payments.payments",
        "payments,  payments.payments,  orders.orders,    inventory.stock",
    })
    void serviceCanReadOnlyItsOwnTables(String service, String ownTable, String otherTable, String anotherTable) {
        JdbcClient database = StoreDatabase.as(service);

        assertThat(count(database, ownTable)).isNotNegative();
        assertThatThrownBy(() -> count(database, otherTable)).hasMessageContaining("permission denied for schema");
        assertThatThrownBy(() -> count(database, anotherTable)).hasMessageContaining("permission denied for schema");
    }

    private static long count(JdbcClient database, String table) {
        return database.sql("SELECT count(*) FROM " + table).query(Long.class).single();
    }
}
