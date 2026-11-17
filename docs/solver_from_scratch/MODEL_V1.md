# HEXUDON — Mô hình toàn đội và heuristic, bản thiết kế v1.1 — đồng hồ chung

Ngày: 17/11/2026. Cập nhật theo thảo luận về 7^N và action nhiều step. Đây là phương án thiết kế để cùng thảo luận, chưa phải solver đã triển khai hoặc đã chứng minh tốt hơn baseline. Không kế thừa cấu trúc tìm kiếm của E013/E019 làm ràng buộc.

Nguồn luật: [rules.md](../../context/rules.md), [đề VN](../official/2026_Procon_Problem%20VI.md), [câu hỏi chưa xác minh](../../context/OPEN_QUESTIONS.md). Tài liệu nền: [STATE_ACTION_GOAL.md](STATE_ACTION_GOAL.md). Các ký hiệu và heuristic dưới đây là đề xuất, không phải luật BTC.

## 1. Goal chính thức và thời điểm kết thúc

Gọi B là tập loại udon trên map, C_d là tập loại thực thu ngày d, U_d là số suất, R_d là thời gian phản hồi. Tối đa theo thứ tự từ điển:

```text
G = ( |hợp_d C_d|, tổng_d |C_d|, tổng_d U_d, -tổng_d R_d ).
```

Không đánh đổi một loại bằng một số suất tùy chọn. Thu đủ loại một ngày là một mục tiêu mong muốn khi khả thi, không phải điều kiện plan hợp lệ. Thu đủ loại cũng chưa kết thúc tìm kiếm: vẫn có thể tăng suất và cải thiện trạng thái cho ngày sau.

- Một ngày kết thúc khi t = S_d, mọi action hoàn thành, số bước mỗi xe đúng S_d.
- Trận kết thúc sau ngày cuối; khi đó mới có giá trị G đầy đủ.
- Hết ngân sách tính toán: xuất kế hoạch hợp lệ tốt nhất hiện có, không có nghĩa đã tìm tối ưu.
- Thời gian phản hồi là chi phí tính toán/nộp bài, không phải số bước xe chạy. Số bước ít chỉ là tài nguyên/heuristic, không là tiêu chí 4 của BTC.

## 2. Ba lớp dữ liệu phải tách riêng

### Cấu hình K — dữ liệu nền

Map lục giác, địa hình; spot/vị trí/brand/kho tối đa; F_max; số xe và vị trí xuất phát; lịch S_d; hạn trả lời; ngưỡng traffic. Không sao chép cả map vào mỗi node tìm kiếm.

### Quan sát và bộ nhớ — dữ liệu solver được phép có

State thật đầu ngày: vị trí, xăng, vai trò xe và traffic hiện tại; kết quả đã thu, lịch sử quan sát và lưu lượng của đội mình đã biết. Traffic tương lai và lịch trình đối thủ không được giả làm dữ liệu thật. Phần bị ẩn khiến bài toán nhiều ngày không có chuyển trạng thái xác định chỉ từ quan sát hiện tại; cần mô hình dự đoán/độ bất định riêng.

### State tìm kiếm X[d,t] — toàn đội trên đồng hồ chung

```text
X = {
  day, t,                         # cùng ngày và cùng thời điểm toàn đội
  agents[i]: {
    role, pos, fuel,
    pending_action               # đích, số bước còn lại, chi phí đã cam kết
  },
  remaining_stock[v],             # kho dùng chung trong nội bộ đội
  collected_spots[i],             # spot đã nhận suất hôm nay của từng xe
  collected_today,                # C: các loại đã thực thu hôm nay
  collected_match_before_day,     # H0 cố định trong ngày; H = H0 hợp C
  completed_daily_type_sum,       # tổng loại của các ngày đã kết thúc
  servings_completed_days,
  servings_today,
  traffic_today,                 # cố định trong ngày; chia sẻ dữ liệu đọc
  own_road_stays,                 # lịch sử cần cho mô hình traffic nhiều ngày
  appointments,                 # nếu có các cuộc hẹn đã cam kết trong macro
  parent_and_action              # khôi phục plan; có thể lưu ngoài khóa state
}
```

**Quy ước:** X[d,t] là frame sau khi xử lý xong bước t, trước khi gán lệnh mới; transition cơ sở tiến đúng một step. Ở t=0 chưa tự thu udon/tiếp xăng. Chỉ xe rảnh nhận lệnh mới. Mọi xe cùng t; action có thể hoàn thành khác thời điểm.

`pending_action` cần thiết vì một nước đi có thể mất 1–4 bước, các xe không hoàn thành cùng lúc. Không cho xe đổi hướng khi chưa hoàn thành action. Nếu chỉ lưu vị trí/xăng mà bỏ cam kết đang chạy, hai state trông giống nhau có thể có tương lai khác nhau.

Giữ `remaining_stock` và `collected_spots` theo xe để không đếm trùng suất. Chỉ cập nhật loại/suất khi transition xác nhận thu thành công, không cộng thưởng ngay khi gán đích.

`appointments` là ràng buộc của biểu diễn macro đang dùng, không phải luật môi trường. Nếu chuyển toàn bộ sang action nguyên tử và không còn cam kết macro thì nó có thể không cần thiết. Các vector điểm có thể được lưu như nhãn của node thay vì mọi thành phần đều nằm trong khóa dedup.

## 3. Action cơ sở đã chốt; macro chưa chốt

Tại X[d,t], xe rảnh chọn MOVE một hướng hợp lệ hoặc WAIT_ONE. Xe bận chỉ CONTINUE, không thay hướng. Action chung là vector lựa chọn của toàn đội, gán trước khi xử lý t+1. CONTINUE là ký hiệu nội bộ, không là mã lệnh API.

```text
b(X) = tích_i |A_i(X)| <= 7^N
```

Xe bận có |A_i|=1. Giới hạn 7^N chỉ đúng khi mô hình cho sáu hướng + chờ một step; nếu cho mọi k của WAIT(k) làm lựa chọn riêng thì số nhánh đã khác. Chờ liên tiếp có thể nén -k lúc xuất plan.

Trong mô hình nguyên tử, tìm kiếm tự chọn từng hướng và chuỗi hướng tạo thành đường; không bắt buộc Dijkstra thực hiện đường ấy. Dijkstra có thể dùng để tính heuristic/cận. Việc chọn điểm đến rồi dùng đường Dijkstra là một mô hình action mức cao khác, chưa được chọn làm nền mặc định.

Macro VISIT(i,v,path), MEET(i,j,p), RELOCATE(i,p,path), WAIT(i,k) nếu dùng sau này phải biên dịch về cùng timeline. Các cuộc hẹn cần cả vị trí và thời gian; không giả định một depot cố định hoặc tự đặt bình đầy khi gán T. Tập macro và số nhánh phải công bố riêng, không gọi là 7^N. Không tự giới hạn cuộc hẹn vào ô đồng bằng không spot nếu luật cho phép ô đi được khác.

Đường cụ thể quan trọng vì udon đi ngang và lưu lượng đường. Chỉ xét step–fuel là tầng tìm đường thuần; không có nghĩa các đường ngang chi phí nhưng khác spot đi qua đều tương đương trong kế hoạch đội.

## 4. Transition cơ sở và đồng bộ thời gian

```text
X[d,t], sau xử lý frame t
  → gán MOVE/WAIT_ONE cho xe rảnh, CONTINUE cho xe bận
  → toàn đội tiến đúng 1 step
  → hoàn tất MOVE: tới ô mới, trừ xăng; hoàn tất WAIT: trở về rảnh
  → thu udon → tiếp xăng theo vị trí frame t+1
  → ghi kho, mask, tập loại, suất, lưu lượng đường
  → X[d,t+1].
```

Ví dụ: A đi từ đồng bằng mất 2 step, B đi từ đường thoáng mất 1. Tại t=1 A còn một bước nên chỉ CONTINUE; B đã tới đích nên được chọn lệnh mới cho khoảng 1→2. Cả hai vẫn dùng chung đồng hồ, không có thời gian riêng từng xe.

Một action mức cao nếu được dùng không tự đồng nghĩa một bước thời gian. Nhảy tới sự kiện là tối ưu thực thi có điều kiện, phải tương đương mô hình từng frame; không bỏ qua thu udon, tiếp xăng hoặc lưu lượng giữa các mốc. Một node chứa lịch tuyến chưa hoàn chỉnh của các xe là node kế hoạch, không được coi các prefix khác thời điểm là state vật lý X[d,t].

Chi tiết schema, số nhánh, ví dụ và thứ tự cập nhật nằm ở [STATE_ACTION_GOAL.md, mục 6–8](STATE_ACTION_GOAL.md). Các heuristic phía dưới là đề xuất chưa triển khai, không thay thế định nghĩa state/action cơ sở này.

Hợp đồng chi tiết:

- Chi phí đi dựa trên ô xuất phát: đồng bằng 2 bước/1 xăng; đường 1/2/4 bước và 2 xăng theo traffic; núi 3 bước/2 xăng. Xe tiếp tế không tốn xăng.
- Không đi ao, ra ngoài map, vượt bước ngày hay thiếu xăng để khởi động nước đi. Trường hợp có thể được nạp trong khi đang rời ô nhưng thiếu xăng lúc khởi động còn Q5; bản v1 dùng quy tắc bảo thủ của simulator, không tận dụng trường hợp chưa xác minh.
- Tới ô mới: cập nhật tiêu hao theo simulator; nếu đồng vị trí xe tiếp tế ở frame hợp lệ thì nạp đầy. Không tự đặt f=F_max chỉ vì đã gán đích cuộc hẹn.
- Thu udon theo frame và kho thực: tối đa một suất/xe/spot/ngày. Đi ngang spot cũng được thu nếu đủ điều kiện; đậu qua đêm thu từ bước 1 hôm sau. Hai xe tới cùng kho ít phải theo đúng quy tắc simulator, không đếm suất cho cả hai ngoài kho.
- Cuối ngày: giữ vị trí và xăng, chốt điểm ngày; hôm sau kho nạp lại, xóa mask spot theo xe và tập C; giữ H và tổng điểm. Traffic thật ngày sau lấy từ quan sát mới.

Chưa viết một simulator thứ hai. Bản tối ưu transition/macro phải đối chiếu từng frame với simulator hiện có trên các ví dụ nhỏ trước khi dùng để chấm ứng viên.

## 5. Khoảng cách: cần biết đang tối ưu đại lượng nào

Với đường p từ u tới v trong traffic hôm nay:

```text
T(p) = tổng chi phí bước khi rời mỗi ô trên đường
F(p) = tổng chi phí xăng khi rời mỗi ô trên đường

d_T(u,v) = min_p T(p)
d_F(u,v) = min_p F(p)
d_T^f(u,v) = min_{p: F(p) <= f} T(p)   # chưa tính tiếp nhiên liệu
```

Không cộng giá trị d_T và d_F rồi coi đó là một đường có cả hai tối ưu; hai giá trị có thể thuộc hai đường khác nhau. Biết `d_T <= bước còn` và `d_F <= xăng còn` riêng lẻ chưa chứng minh có một đường thỏa cả hai.

Ví dụ còn 8 bước và 4 xăng: đường A có (T,F)=(6,7), đường B=(10,3). Cả min T=6 và min F=3 đều qua kiểm tra riêng, nhưng không đường nào trong hai đường này hợp lệ. Cần đường đồng thời thỏa tài nguyên, hoặc tập nhãn (T,F,path) không bị trội.

Trong giai đoạn tạo ứng viên có thể dùng `T + lambda*F`, nhưng đó là cách chọn đánh đổi, không phải mục tiêu chính thức và không bảo đảm giữ mọi đường cần thiết. Hai đường ngang T/F nhưng đi qua các spot khác nhau cũng chưa tương đương nếu việc thu dọc đường có giá trị.

## 6. Cuộc hẹn tiếp nhiên liệu là một hành động tìm kiếm thật

Tại một state không có action đang chạy, xét xe tuần tra i và tiếp tế j cùng bắt đầu ra quyết định ở thời điểm t. Chọn đường cụ thể tới p, thời gian di chuyển a_i,a_j:

```text
m = max(t + a_i, t + a_j, t + 1)
wait_i = m - (t + a_i)
wait_j = m - (t + a_j)
```

Điều kiện cần: m<=S_d; xe tuần tra đủ xăng trên đường tới p; không phá cuộc hẹn cũ. Với xe đang chạy/đã có lịch, thay t+a_i bằng thời gian đến thực theo lịch và kiểm tra cùng-ô theo frame. Điều kiện thời gian ở trên không thay thế kiểm tra lịch đầy đủ.

Đến frame gặp hợp lệ, i được nạp F_max; từ state sau gặp, tìm kiếm tiếp tục xét VISIT/MEET/RELOCATE mới. Đây là cách biểu diễn `lấy udon → gặp tiếp tế → lấy tiếp` ngay trong không gian tìm kiếm.

Ví dụ: xăng ban đầu 10; Đầu→A tốn 4, A→B tốn 4; B→C tốn 4 nên không đi trực tiếp. Nếu B→p tốn 1, ở p có tiếp tế đúng thời gian, p→C tốn 3 thì tuyến Đầu→A→B→p→C có thể hợp lệ. Vẫn phải kiểm tra tổng bước và lịch tiếp tế; không kết luận chỉ bằng phép cộng xăng.

## 7. Heuristic: bốn vai trò khác nhau

Không gọi tất cả các hàm dưới đây là khoảng cách chính xác tới goal. Đây là bài toán tối đa phần thưởng theo tài nguyên và nhiều ngày, không có một ô goal duy nhất.

### 7.1. Khoảng thiếu so với trần, để mô tả trạng thái

```text
missing_match = |B \ H|
missing_today = |B \ C|
extra_servings_upper = tổng_v min(kho_còn[v], số xe tuần tra chưa lấy ở v hôm nay)
```

`missing_*` không phải số bước tối thiểu cần đi; `extra_servings_upper` bỏ qua khoảng cách/xăng nên là cận trên lỏng, không phải số suất bảo đảm lấy được. Nếu hết bước thì phần thưởng bổ sung bằng 0.

### 7.2. Cận tiếp cận một loại, dùng để chứng minh một số bất khả thi

Tại state các xe đều không có action đang chạy, với loại g chưa thu hôm nay:

```text
tau_g = min_{xe tuần tra i, spot v thuộc g còn kho và i chưa lấy} d_T(pos_i,v)
slack_g = (S_d - t) - tau_g
```

Tính d_T bỏ qua xăng, cuộc hẹn và sự cạnh tranh giữa xe. Nếu tau_g > S_d-t thì không thể thu g hôm nay từ state ấy kể cả xăng vô hạn. Nếu tau_g<=S_d-t thì CHƯA chứng minh lấy được g, càng chưa chứng minh lấy được mọi loại đồng thời.

State đang có action chạy phải tính cận với các cam kết di chuyển, đồng thời tính udon có thể thu tại ô nguồn trong thời gian còn đứng đó. Không áp công thức xe đang rảnh cho mọi frame; bỏ qua phần nước đi đã thực hiện có thể tạo cận sai. V1 chỉ dùng phép chứng minh đơn giản trên biên state rảnh hoặc cận đã kiểm chứng tương đương.

### 7.3. Ưu tiên sinh action: loại khẩn cấp, ít xe có thể phục vụ

Gọi n_g là số xe có một đường đã tìm được thỏa bước và xăng tới g, chưa tính nạp thêm. Với g có ít nhất một ứng viên:

```text
urgency(g) = 1 / [ n_g * (1 + max(0,slack_g)) ]
```

Ưu tiên riêng loại mới cả trận, rồi loại chưa có hôm nay; trong cùng nhóm có thể dùng urgency để thử loại ít lựa chọn và sắp hết thời gian trước. Nếu n_g=0: thử sinh cuộc hẹn tiếp xăng, không chia cho 0 và không tự kết luận g bất khả thi vì xe có thể nạp thêm.

Đây là độ ưu tiên ACTION, không phải điểm tốt của STATE. Nếu lấy urgency lớn làm điểm state tốt, thuật toán có thể thích đưa xe vào thế nguy cấp. Đối với state, slack và số xe có thể phục vụ lớn hơn thường thể hiện độ dư tốt hơn khi các thành phần khác bằng nhau.

### 7.4. Giá trị một cuộc hẹn

Đánh giá qua số udon/loại nó mở ra và thời gian cả hai xe phải bỏ ra, không qua lượng xăng nạp đơn thuần. Xăng đầy không trực tiếp có điểm BTC.

```text
delta_value(meet) = phần thưởng khả thi ước lượng sau gặp
                    - phần thưởng khả thi ước lượng nếu không gặp
coordination_cost = tổng thời gian đi vòng và chờ tăng thêm
```

Cả hai là heuristic cần đo độ sai. Có thể dùng tỷ lệ lợi ích/chi phí trong cùng nhóm ưu tiên, không dùng để đổi một loại ưu tiên cao thành tùy ý nhiều suất.

## 8. Đánh giá state ngày mai, không giả định biết traffic tương lai

Ghi chú mục tiêu, trần điểm và công thức `V = g_hôm_nay + h_tương_lai` được thống nhất tại [STATE_ACTION_GOAL.md, mục 2.5–2.9](STATE_ACTION_GOAL.md). Phạm vi hiện tại là tối ưu một ngày trước; các heuristic ngày mai bên dưới là đề xuất cho giai đoạn sau.

Bước đầu dùng hai tín hiệu riêng, chưa cộng thưởng rollout thành sự thật:

1. **Tiếp cận loại từ vị trí cuối ngày.** Với các kịch bản traffic omega (giữ traffic hiện tại, đường thoáng, đường xấu hợp luật...), tính khả năng và slack tới từng loại với ngân sách S_(d+1). Các kịch bản/độ tin cậy là mô hình chủ động, không phải nhiễu thật được mở trước.
2. **Khả năng hoạt động của xe.** Xăng còn lại, khả năng tới spot hữu ích, khả năng tới xe tiếp tế đúng giờ và chi phí hẹn đầu ngày sau. Không chỉ cộng tổng lượng xăng; một xe đầy ở góc xa có thể kém hữu ích hơn xe ít xăng nhưng gần loại hiếm/xe tiếp tế.

Cận mạnh không cần dự đoán traffic: dùng mọi đường bộ thông thoáng để tính đường NHANH NHẤT CÓ THỂ, bỏ qua xăng. Nếu từ tất cả vị trí cuối ngày tới g vẫn cần nhiều hơn S_(d+1), thì g không thể tới được ngày sau với mọi traffic chậm hơn. Đây là cận bảo vệ, không thay thế giải phối hợp cả đội.

Một heuristic độ dư có thể thử là:

```text
end_risk = số loại bị cận lạc quan chứng minh không thể tới ngày sau
           + rủi ro thiếu độ dư theo các kịch bản traffic
```

Không gom thành một số có trọng số trước khi công bố các mức ưu tiên và kiểm chứng. Không suy từ việc từng loại riêng lẻ tới được sang cả đội chắc chắn lấy đủ mọi loại.

## 9. Chọn state và cắt nhánh

- Luật không hợp lệ: loại ngay, độc lập heuristic.
- Chứng minh không thể lấy một loại chỉ loại mục tiêu/nhánh liên quan nếu có lời giải tốt hơn/cận phù hợp; không gọi cả plan bất hợp lệ vì không đủ loại.
- Với kế hoạch hoàn chỉnh cùng chân trời, so bằng điểm luật; đánh giá tương lai/độ bất định phải ghi riêng nếu trận chưa kết thúc.
- Với state chưa hoàn chỉnh, xét phần đã thu VÀ khả năng thu tiếp; không giữ chỉ state đang nhiều udon nhất vì tuyến dài có thể có phần thưởng đến muộn.
- Chỉ cắt theo cận khi cận lạc quan trên CÙNG chân trời không thể vượt incumbent hợp lệ. Các đại lượng urgency/end_risk là heuristic, không là cận an toàn để tuyên bố tối ưu.
- Chưa đồng nhất hai state chỉ vì trùng vị trí và tập spot. Còn xăng, thời điểm, trạng thái xe khác, kho, các cuộc hẹn và lịch sử giao thông ảnh hưởng tương lai.
- Chưa chọn beam/A*/MCTS/ALNS ở bản này. Biểu diễn và tiêu chí phải được kiểm tra trước; thuật toán nào cắt nhánh heuristic phải ghi rõ không bảo đảm tối ưu.

## 10. Hợp đồng kiểm chứng trước khi chọn thuật toán

Các tình huống cần một oracle mô phỏng trên map nhỏ:

1. Hai xe tới một spot cùng bước với kho chỉ còn một suất.
2. Xe tuần tra đến trước tiếp tế, tiếp tế đến trước tuần tra, và cả hai tới cùng bước.
3. Hai xe tuần tra cùng được tiếp ở một frame; tiếp tế rời đi sớm làm cuộc hẹn thất bại.
4. Một xe đang di chuyển, xe khác hoàn thành hẹn/thu udon; đồng hồ không được chạy riêng từng tuyến.
5. Đi ngang một spot không có trong danh sách waypoint vẫn thu udon đúng.
6. Đậu qua đêm, bước 1 thu lại; mask/kho reset nhưng vị trí/xăng được giữ.
7. Hai đường nhanh/tốn xăng và chậm/ít xăng: không ghép hai cực trị thành một đường giả.
8. Cận bất khả thi không loại một tuyến thật có thể hoàn thành, đặc biệt giữa action nhiều bước.
9. Không đọc traffic tương lai trong dự báo, không giả định số đội cố định cho mọi chế độ.

Chưa thêm test/code vào production ở bản thiết kế này. Bước thực hiện kế tiếp là chốt schema state và hợp đồng transition, kiểm chứng ví dụ nhỏ; sau đó mới thử thuật toán tìm kiếm và heuristic trên dev với protocol riêng.
