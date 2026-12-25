package breakandfix.e2e;

import java.util.UUID;
import org.springframework.jdbc.core.simple.JdbcClient;

/** A product used by one test only, so stock counts are not affected by other tests or by earlier runs. */
record TestProduct(String sku) {

    private static final JdbcClient INVENTORY = StoreDatabase.as("inventory");

    static TestProduct withStock(int available) {
        String sku = "test-" + UUID.randomUUID();
        INVENTORY.sql("INSERT INTO inventory.stock (sku, available, unit_price_cents) VALUES (?, ?, 1000)")
                .params(sku, available)
                .update();
        return new TestProduct(sku);
    }

    int available() {
        return INVENTORY.sql("SELECT available FROM inventory.stock WHERE sku = ?")
                .param(sku)
                .query(Integer.class)
                .single();
    }
}
