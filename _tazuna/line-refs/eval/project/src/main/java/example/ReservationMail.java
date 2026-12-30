package example;

/** 予約の確認のメール（M-00003）。 */
public class ReservationMail {
    // 成立と同じトランザクションで送信要求を記録する（S-22-006/D-04004/7）
    public void onReserved(long reservationId) {
    }
}
