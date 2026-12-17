import java.io.OutputStreamWriter;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;

/** UI dump with XML sanitation; optional text entry restricted to Zalo search fields. */
public final class ZgUiDump {
    private static int invalid;
    private static int visited;
    private static final int MAX_NODES = 12000;

    public static boolean isSearchId(String id) {
        return "com.zing.zalo:id/searchEditTxt".equals(id) ||
                "com.zing.zalo:id/edit_search".equals(id);
    }

    private static int setSearch(Object n, String query, int depth) throws Exception {
        if (depth > 100) throw new IllegalStateException();
        String id = String.valueOf(call(n, "getViewIdResourceName"));
        if (isSearchId(id) && Boolean.TRUE.equals(call(n, "isFocused")) &&
                "android.widget.EditText".equals(String.valueOf(call(n, "getClassName")))) {
            Class<?> bundleType = Class.forName("android.os.Bundle");
            Object bundle = bundleType.getConstructor().newInstance();
            bundleType.getMethod("putCharSequence", String.class, CharSequence.class).invoke(bundle,
                    "ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE", query);
            boolean changed = (Boolean)n.getClass().getMethod("performAction", int.class, bundleType)
                    .invoke(n, 2097152, bundle);
            if (!changed) throw new IllegalStateException();
            return 1;
        }
        int found = 0;
        int count = (Integer)call(n, "getChildCount");
        Method getChild = n.getClass().getMethod("getChild", int.class);
        for (int i = 0; i < count; i++) {
            Object child = getChild.invoke(n, i);
            if (child == null) continue;
            try { found += setSearch(child, query, depth + 1); }
            finally { call(child, "recycle"); }
        }
        return found;
    }

    private static Object call(Object object, String name) throws Exception {
        return object.getClass().getMethod(name).invoke(object);
    }

    public static String xml(String input) {
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < input.length();) {
            int c = input.codePointAt(i);
            i += Character.charCount(c);
            if (!(c == 9 || c == 10 || c == 13 || c >= 32 && c <= 0xd7ff ||
                    c >= 0xe000 && c <= 0xfffd || c >= 0x10000 && c <= 0x10ffff)) {
                c = 0xfffd;
                invalid++;
            }
            switch (c) {
                case '&': out.append("&amp;"); break;
                case '<': out.append("&lt;"); break;
                case '>': out.append("&gt;"); break;
                case '"': out.append("&quot;"); break;
                case 9: out.append("&#9;"); break;
                case 10: out.append("&#10;"); break;
                case 13: out.append("&#13;"); break;
                default: out.appendCodePoint(c);
            }
        }
        return out.toString();
    }

    private static void attr(StringBuilder out, String key, Object value) {
        String original = value == null ? "" : value.toString();
        int before = invalid;
        String escaped = xml(original);
        out.append(' ').append(key).append("=\"")
                .append(escaped).append('"');
        if (before != invalid) {
            // Keep exact UTF-16 code units, including NUL and unpaired surrogates.
            byte[] units = new byte[original.length() * 2];
            for (int i = 0; i < original.length(); i++) {
                units[2 * i] = (byte)(original.charAt(i) >>> 8);
                units[2 * i + 1] = (byte)original.charAt(i);
            }
            out.append(" zg-original-").append(key).append("-utf16be=\"")
                    .append(java.util.Base64.getEncoder().encodeToString(units)).append('"');
        }
    }

    private static void node(Object n, StringBuilder out, int index, int depth) throws Exception {
        if (++visited > MAX_NODES || depth > 100) throw new IllegalStateException();
        out.append("<node");
        attr(out, "index", index);
        String[][] fields = {{"text", "getText"}, {"resource-id", "getViewIdResourceName"},
                {"class", "getClassName"}, {"package", "getPackageName"},
                {"content-desc", "getContentDescription"}, {"checkable", "isCheckable"},
                {"checked", "isChecked"}, {"clickable", "isClickable"},
                {"enabled", "isEnabled"}, {"focusable", "isFocusable"},
                {"focused", "isFocused"}, {"scrollable", "isScrollable"},
                {"long-clickable", "isLongClickable"}, {"selected", "isSelected"}};
        for (String[] field : fields) attr(out, field[0], call(n, field[1]));
        Class<?> rectClass = Class.forName("android.graphics.Rect");
        Object rect = rectClass.getConstructor().newInstance();
        n.getClass().getMethod("getBoundsInScreen", rectClass).invoke(n, rect);
        String box = "[" + rectClass.getField("left").getInt(rect) + "," +
                rectClass.getField("top").getInt(rect) + "][" +
                rectClass.getField("right").getInt(rect) + "," +
                rectClass.getField("bottom").getInt(rect) + "]";
        attr(out, "bounds", box);
        out.append('>');
        int count = (Integer)call(n, "getChildCount");
        Method getChild = n.getClass().getMethod("getChild", int.class);
        for (int i = 0; i < count; i++) {
            Object child = getChild.invoke(n, i);
            if (child == null) continue;
            try {
                if ((Boolean)call(child, "isVisibleToUser")) node(child, out, i, depth + 1);
            } finally {
                call(child, "recycle");
            }
        }
        out.append("</node>");
    }

    public static void main(String[] args) {
        Object wrapper = null;
        boolean ok = false;
        try {
            Class<?> type = Class.forName("com.android.uiautomator.core.UiAutomationShellWrapper");
            wrapper = type.getConstructor().newInstance();
            call(wrapper, "connect");
            type.getMethod("setCompressedLayoutHierarchy", boolean.class).invoke(wrapper, false);
            Object automation = call(wrapper, "getUiAutomation");
            try {
                automation.getClass().getMethod("waitForIdle", long.class, long.class)
                        .invoke(automation, 400L, 3000L);
            } catch (InvocationTargetException timeout) {
                // Do not navigate or accept a partial dump. Read the current root below.
                if (!(timeout.getCause() instanceof java.util.concurrent.TimeoutException)) throw timeout;
            }
            Object root = call(automation, "getRootInActiveWindow");
            if (root == null) throw new IllegalStateException();
            if (args.length != 0) {
                if (args.length != 2 || !"--set-search".equals(args[0]) ||
                        args[1].length() > 200 || args[1].indexOf('\0') >= 0)
                    throw new IllegalArgumentException();
                try {
                    if (setSearch(root, args[1], 0) != 1) throw new IllegalStateException();
                } finally { call(root, "recycle"); }
                Thread.sleep(700);
                root = call(automation, "getRootInActiveWindow");
                if (root == null) throw new IllegalStateException();
            }
            StringBuilder body = new StringBuilder();
            try { node(root, body, 0, 0); }
            finally { call(root, "recycle"); }
            OutputStreamWriter out = new OutputStreamWriter(System.out, StandardCharsets.UTF_8);
            out.write("<?xml version=\"1.0\" encoding=\"UTF-8\"?><hierarchy rotation=\"0\" zg-invalid-codepoints=\"" + invalid + "\">");
            out.write(body.toString());
            out.write("</hierarchy>");
            out.flush();
            ok = true;
        } catch (Exception error) {
            System.err.println("ZG_UI_DUMP_FAILED");
        } finally {
            if (wrapper != null) try { call(wrapper, "disconnect"); } catch (Exception ignored) { }
        }
        System.exit(ok ? 0 : 1);
    }
}
