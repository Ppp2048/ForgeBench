// ForgeBench grader (JVM stacks): JUnit XML -> reward. Runs with the JDK's source launcher, no dependencies:
//   java Evaluate.java <expected.tsv> <junit dir> <verifier log dir>
// expected.tsv: one line per required test, "<kind>\t<classname>::<name>", kind = feature | regression.
// Reward is 1 when every required test passed, else 0. Same rules as evaluate.py.

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;

public class Evaluate {

    record Outcome(String outcome, String message) {}

    public static void main(String[] args) throws Exception {
        Path expected = Path.of(args[0]);
        File junitDir = new File(args[1]);
        Path vdir = Path.of(args[2]);
        Map<String, Outcome> results = new LinkedHashMap<>();
        File[] files = junitDir.listFiles((d, n) -> n.endsWith(".xml"));
        if (files != null) {
            Arrays.sort(files);
            DocumentBuilderFactory f = DocumentBuilderFactory.newInstance();
            f.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
            for (File x : files) {
                NodeList cases;
                try {
                    cases = f.newDocumentBuilder().parse(x).getElementsByTagName("testcase");
                } catch (Exception e) {
                    continue;
                }
                for (int i = 0; i < cases.getLength(); i++) {
                    Element tc = (Element) cases.item(i);
                    String cls = tc.getAttribute("classname"), name = tc.getAttribute("name");
                    String id = cls.isEmpty() ? name : cls + "::" + name;
                    String outcome = "passed", msg = "";
                    for (String tag : new String[] {"failure", "error", "skipped"}) {
                        NodeList el = tc.getElementsByTagName(tag);
                        if (el.getLength() > 0) {
                            outcome = tag.equals("failure") ? "failed" : tag;
                            Element e = (Element) el.item(0);
                            msg = e.getAttribute("message").isEmpty() ? e.getTextContent() : e.getAttribute("message");
                            msg = msg.strip();
                            if (msg.length() > 300) msg = msg.substring(0, 300);
                            break;
                        }
                    }
                    Outcome prev = results.get(id);
                    if (prev != null && !prev.outcome().equals("passed")) continue;
                    results.put(id, new Outcome(outcome, msg));
                }
            }
        }
        Map<String, int[]> counts = new LinkedHashMap<>();
        counts.put("feature", new int[2]);
        counts.put("regression", new int[2]);
        Map<String, List<String>> notPassed = new LinkedHashMap<>();
        notPassed.put("feature", new ArrayList<>());
        notPassed.put("regression", new ArrayList<>());
        int required = 0;
        for (String line : Files.readAllLines(expected, StandardCharsets.UTF_8)) {
            int tab = line.indexOf('\t');
            if (tab < 0) continue;
            String kind = line.substring(0, tab), id = line.substring(tab + 1);
            required++;
            counts.get(kind)[1]++;
            Outcome o = results.get(id);
            if (o != null && o.outcome().equals("passed")) counts.get(kind)[0]++;
            else notPassed.get(kind).add((o == null ? "missing" : o.outcome()) + ": " + id + "  "
                    + (o == null ? "not reported" : o.message()));
        }
        boolean ok = required > 0;
        for (int[] c : counts.values()) ok &= c[0] == c[1];
        int reward = ok ? 1 : 0;
        StringBuilder json = new StringBuilder("{\n \"reward\": " + reward);
        for (String k : counts.keySet()) {
            json.append(",\n \"").append(k).append("\": {\"passed\": ").append(counts.get(k)[0])
                .append(", \"total\": ").append(counts.get(k)[1]).append(", \"not_passed\": [");
            List<String> np = notPassed.get(k);
            for (int i = 0; i < np.size(); i++) json.append(i == 0 ? "" : ", ").append(q(np.get(i)));
            json.append("]}");
        }
        json.append(",\n \"tests_reported\": ").append(results.size()).append("\n}\n");
        Path o = vdir.resolve("forgebench");
        Files.createDirectories(o);
        Files.writeString(o.resolve("result.json"), json.toString(), StandardCharsets.UTF_8);
        StringBuilder summary = new StringBuilder("reward " + reward + ": feature " + counts.get("feature")[0] + "/"
                + counts.get("feature")[1] + ", regression " + counts.get("regression")[0] + "/"
                + counts.get("regression")[1] + ", " + results.size() + " tests reported");
        for (List<String> np : notPassed.values())
            for (String s : np.subList(0, Math.min(20, np.size())))
                summary.append("\n  ").append(s.length() > 200 ? s.substring(0, 200) : s);
        Files.writeString(o.resolve("summary.txt"), summary + "\n", StandardCharsets.UTF_8);
        Files.writeString(vdir.resolve("reward.txt"), reward + "\n", StandardCharsets.UTF_8);
    }

    static String q(String s) {
        StringBuilder b = new StringBuilder("\"");
        for (char c : s.toCharArray()) {
            if (c == '"' || c == '\\') b.append('\\').append(c);
            else if (c < 0x20) b.append(String.format("\\u%04x", (int) c));
            else b.append(c);
        }
        return b.append('"').toString();
    }
}
