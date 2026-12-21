import java.io.File;
import java.util.Arrays;
import oracle.xdo.common.log.Logger;
import oracle.xdo.template.FOProcessor;
import oracle.xdo.template.RTFProcessor;

/**
 * Renders reports with the BI Publisher libraries that come with BI Publisher Desktop.
 * No server is needed. Give one XML file, or a folder to burst one document per file.
 *
 * Usage: java Render template.rtf input.xml|folder outputFolder PDF|XLSX [locale]
 * The locale (en-US or fr-FR) decides how numbers and dates are written.
 */
public class Render {
    public static void main(String[] a) throws Exception {
        if (a.length < 4) {
            System.err.println("usage: Render template.rtf input.xml|folder outputFolder PDF|XLSX [locale]");
            System.exit(2);
        }
        Logger.setLevel(Logger.ERROR);
        String locale = a.length > 4 ? a[4] : "en-US";
        File in = new File(a[1]), out = new File(a[2]);
        out.mkdirs();
        byte format = FOProcessor.class.getField("FORMAT_" + a[3]).getByte(null);
        String ext = a[3].equals("PDF") ? ".pdf" : ".xlsx";

        // Convert the template once; doing it for every document would repeat the same work.
        String xsl = new File(out, new File(a[0]).getName() + ".xsl").getPath();
        RTFProcessor rtf = new RTFProcessor(a[0]);
        rtf.setLocale(locale);
        rtf.setOutput(xsl);
        rtf.process();

        File[] files = in.isDirectory() ? in.listFiles((d, n) -> n.endsWith(".xml")) : new File[] {in};
        if (files == null || files.length == 0 || !files[0].exists()) {
            System.err.println("no XML found at " + in);
            System.exit(1);
        }
        Arrays.sort(files);
        int ok = 0, failed = 0;
        long t0 = System.nanoTime();
        for (int i = 0; i < files.length; i++) {
            String name = files[i].getName().replace(".xml", ext);
            try {
                FOProcessor fo = new FOProcessor();
                fo.setData(files[i].getPath());
                fo.setTemplate(xsl);
                fo.setOutput(new File(out, name).getPath());
                fo.setOutputFormat(format);
                fo.setLocale(locale);
                fo.generate();
                ok++;
            } catch (Exception e) {
                failed++;                       // one bad document must not stop the others
                System.err.println("FAILED " + name + ": " + e);
            }
        }
        new File(xsl).delete();
        double s = (System.nanoTime() - t0) / 1e9;
        System.out.printf("%d documents, %d failed, %.1f s, %.1f per second%n", ok, failed, s, ok / s);
        System.exit(failed == 0 ? 0 : 1);
    }
}
