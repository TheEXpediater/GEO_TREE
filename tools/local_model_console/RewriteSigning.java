import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.util.Properties;

/** Remaps the external Windows keystore path into the read-only /signing mount. */
public final class RewriteSigning {
    public static void main(String[] args) throws Exception {
        Properties properties = new Properties();
        try (FileInputStream input = new FileInputStream(args[0])) {
            properties.load(input);
        }
        String original = properties.getProperty("storeFile");
        if (original == null || original.isBlank()) throw new IllegalArgumentException("Signing storeFile is missing.");
        String normalized = original.replace('\\', '/');
        String name = normalized.substring(normalized.lastIndexOf('/') + 1);
        if (name.isBlank() || name.equals(".") || name.equals("..")) throw new IllegalArgumentException("Signing keystore filename is invalid.");
        File mounted = new File(args[2], name);
        if (!mounted.isFile()) throw new IllegalArgumentException("The signing keystore is not present in the mounted signing directory.");
        properties.setProperty("storeFile", mounted.getAbsolutePath());
        try (FileOutputStream output = new FileOutputStream(args[1])) {
            properties.store(output, "Temporary local APK builder signing configuration");
        }
    }
}
