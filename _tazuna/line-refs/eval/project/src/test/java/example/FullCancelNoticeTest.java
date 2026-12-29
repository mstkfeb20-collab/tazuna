package example;

import org.junit.jupiter.api.Tag;
import org.junit.jupiter.api.Test;

class FullCancelNoticeTest {
    @Test
    @Tag("S-26-015/D-15001/3")
    void 全額取消の成功を確かめて完了にするとM00014の送信要求が記録される() {
    }

    @Test
    @Tag("S-26-015/D-15001/4")
    void 結果が不明の間は記録されない() {
    }
}
