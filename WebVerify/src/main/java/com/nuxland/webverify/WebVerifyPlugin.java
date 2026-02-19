package com.nuxland.webverify;

import org.bukkit.Bukkit;
import org.bukkit.entity.Player;
import org.bukkit.plugin.java.JavaPlugin;
import net.kyori.adventure.text.Component;
import net.kyori.adventure.text.format.NamedTextColor;
import net.kyori.adventure.text.format.TextDecoration;
import net.kyori.adventure.text.event.ClickEvent;
import net.kyori.adventure.text.event.HoverEvent;

import java.sql.*;
import java.util.logging.Level;

public class WebVerifyPlugin extends JavaPlugin {

    private String dbHost, dbName, dbUser, dbPass;
    private int dbPort, checkInterval;

    @Override
    public void onEnable() {
        saveDefaultConfig();

        dbHost = getConfig().getString("mysql.host");
        dbPort = getConfig().getInt("mysql.port", 3306);
        dbName = getConfig().getString("mysql.database");
        dbUser = getConfig().getString("mysql.username");
        dbPass = getConfig().getString("mysql.password");
        checkInterval = getConfig().getInt("check-interval", 3);

        // Create table if not exists
        createTable();

        // Schedule repeating task to check for pending codes
        long intervalTicks = checkInterval * 20L; // seconds to ticks
        Bukkit.getScheduler().runTaskTimerAsynchronously(this, this::checkPendingCodes, 40L, intervalTicks);

        getLogger().info("WebVerify enabled! Checking for codes every " + checkInterval + "s");
    }

    private Connection getConnection() throws SQLException {
        String url = "jdbc:mysql://" + dbHost + ":" + dbPort + "/" + dbName
                + "?useSSL=false&allowPublicKeyRetrieval=true&autoReconnect=true&useUnicode=true&characterEncoding=UTF-8";
        return DriverManager.getConnection(url, dbUser, dbPass);
    }

    private void createTable() {
        try (Connection conn = getConnection();
             Statement stmt = conn.createStatement()) {
            stmt.executeUpdate(
                "CREATE TABLE IF NOT EXISTS web_verify_codes (" +
                "  id INT AUTO_INCREMENT PRIMARY KEY," +
                "  player_name VARCHAR(64) NOT NULL," +
                "  code VARCHAR(10) NOT NULL," +
                "  delivered TINYINT DEFAULT 0," +
                "  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP" +
                ")"
            );
            getLogger().info("Table web_verify_codes ready.");
        } catch (SQLException e) {
            getLogger().log(Level.SEVERE, "Failed to create table!", e);
        }
    }

    private void checkPendingCodes() {
        try (Connection conn = getConnection();
             PreparedStatement ps = conn.prepareStatement(
                 "SELECT id, player_name, code FROM web_verify_codes WHERE delivered = 0"
             );
             ResultSet rs = ps.executeQuery()) {

            while (rs.next()) {
                int id = rs.getInt("id");
                String playerName = rs.getString("player_name");
                String code = rs.getString("code");

                Player player = Bukkit.getPlayerExact(playerName);
                if (player != null && player.isOnline()) {
                    // Send message on the main thread
                    Bukkit.getScheduler().runTask(this, () -> sendCodeMessage(player, code));

                    // Mark as delivered
                    try (PreparedStatement update = conn.prepareStatement(
                            "UPDATE web_verify_codes SET delivered = 1 WHERE id = ?")) {
                        update.setInt(1, id);
                        update.executeUpdate();
                    }
                }
            }
        } catch (SQLException e) {
            getLogger().log(Level.WARNING, "Error checking verification codes", e);
        }
    }

    private void sendCodeMessage(Player player, String code) {
        player.sendMessage(Component.empty());
        player.sendMessage(Component.text("═══════════════════════════").color(NamedTextColor.GOLD));
        player.sendMessage(
            Component.text("  ").append(
                Component.text("Код верифікації для сайту")
                    .color(NamedTextColor.YELLOW)
                    .decorate(TextDecoration.BOLD)
            )
        );
        player.sendMessage(
            Component.text("  Ваш код: ").color(NamedTextColor.WHITE).append(
                Component.text(code)
                    .color(NamedTextColor.GREEN)
                    .decorate(TextDecoration.BOLD)
                    .clickEvent(ClickEvent.copyToClipboard(code))
                    .hoverEvent(HoverEvent.showText(
                        Component.text("Натисни щоб скопіювати").color(NamedTextColor.GRAY)
                    ))
            )
        );
        player.sendMessage(
            Component.text("  Введіть цей код на сайті.").color(NamedTextColor.GRAY)
        );
        player.sendMessage(
            Component.text("  Код дійсний 5 хвилин.").color(NamedTextColor.GRAY)
        );
        player.sendMessage(Component.text("═══════════════════════════").color(NamedTextColor.GOLD));
        player.sendMessage(Component.empty());
    }

    @Override
    public void onDisable() {
        getLogger().info("WebVerify disabled.");
    }
}
