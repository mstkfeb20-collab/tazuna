package example;

/** 支払期限切れで取り消した予約の後からの成功による全額取消のお知らせ（M-00014）。 */
public class FullCancelNotice {
    // 全額取消の成功を確かめて要求を完了にするのと同じトランザクションで、送信要求を記録する（S-22-012/D-04004/7）
    public void onFullCancelDone(long requestId) {
    }
}
