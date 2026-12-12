"""Nội dung bổ sung (dotnet): bài học, câu hỏi, case, lab thêm vào SPEC. Schema: ../pocket-techkit/CONTENT_SCHEMA.md."""

T_DI = "DI, Lifetimes & Design"
T_PIPE = "ASP.NET Core Pipeline & Config"
T_DIST = "Distributed: Outbox/Inbox/Saga/MQ"

LESSONS = [
	{
		"id": "dn_x_keyed_factory",
		"level": "mid",
		"title": "Keyed Services (.NET 8), Factory & chọn implementation lúc runtime",
		"steps": [
			{
				"tag": "Bản chất",
				"heading": "Nhiều implementation cùng một interface: Keyed Services",
				"body": "Trước .NET 8, khi có `INotifier` với hai cách gửi (Email, Sms), bạn phải inject `IEnumerable<INotifier>` rồi tự lọc, hoặc đụng vào `IServiceProvider`. Từ .NET 8, container hỗ trợ keyed services: đăng ký bằng `AddKeyedSingleton/Scoped/Transient<TService, TImpl>(key)` và nhận bằng `[FromKeyedServices(key)]` ở constructor hoặc tham số endpoint. Khi key chỉ biết lúc chạy, dùng `GetRequiredKeyedService<T>(key)` trên scope hiện tại.",
				"code": "builder.Services.AddKeyedSingleton<INotifier, EmailNotifier>(\"email\");\nbuilder.Services.AddKeyedSingleton<INotifier, SmsNotifier>(\"sms\");\n\napp.MapPost(\"/notify/email\", ([FromKeyedServices(\"email\")] INotifier n, Msg m) => n.SendAsync(m));\n\n// key chỉ biết lúc runtime:\nvar n2 = scope.ServiceProvider.GetRequiredKeyedService<INotifier>(channel);",
				"fact": "Key là một object nên chuỗi hoặc enum đều dùng được; enum dễ refactor hơn chuỗi vì sai tên là lỗi biên dịch, còn gõ nhầm chuỗi chỉ lộ ra lúc resolve.",
				"takeaway": "Cần chọn 1 trong nhiều implementation theo tên: dùng keyed services (.NET 8+) thay cho IEnumerable tự lọc hoặc IServiceProvider.",
			},
			{
				"tag": "Thực tế",
				"heading": "Khi nào factory là hợp lệ, khi nào là service locator trá hình",
				"body": "Container của Microsoft không tự resolve `Func<T>` hay `Lazy<T>` như vài container khác. Factory hợp lệ trong ba tình huống: (1) cần tạo đối tượng có tham số chỉ biết lúc chạy, (2) cần vòng đời NGẮN hơn consumer, ví dụ `IDbContextFactory<AppDb>` trong singleton, (3) cần chọn implementation theo key, ví dụ một `PaymentGatewayFactory` có `switch` rõ ràng. Tài liệu chính thức khuyên tránh biến thể 'inject một factory rồi để nó resolve mọi thứ lúc runtime' vì nó trộn hai kiểu IoC.",
				"diagram": (
					"TỐT : Singleton -> IDbContextFactory<AppDb>\n"
					"                   -> CreateDbContextAsync() mỗi job\n"
					"TỐT : Checkout -> IPaymentGatewayFactory.For(\"momo\")\n"
					"XẤU : Foo -> Func<Type, object> -> resolve bất kỳ thứ gì"
				),
				"code": "public interface IPaymentGatewayFactory { IPaymentGateway For(string code); }\n\npublic sealed class PaymentGatewayFactory(\n    [FromKeyedServices(\"momo\")] IPaymentGateway momo,\n    [FromKeyedServices(\"vnpay\")] IPaymentGateway vnpay) : IPaymentGatewayFactory\n{\n    public IPaymentGateway For(string code) => code switch\n    {\n        \"momo\" => momo,\n        \"vnpay\" => vnpay,\n        _ => throw new ArgumentOutOfRangeException(nameof(code)),\n    };\n}",
				"takeaway": "Factory nhỏ, có tên nghiệp vụ và danh sách lựa chọn rõ ràng thì ổn; `Func<Type, object>` hoặc inject IServiceProvider là service locator.",
			},
			{
				"tag": "Why-Not",
				"heading": "Hỏi ngược: Sao không inject IServiceProvider rồi GetService ở chỗ cần?",
				"body": (
					"1) Dependency bị giấu: constructor không còn nói class cần gì nên unit test phải dựng cả container, đọc code không biết chạm tới những service nào.\n"
					"2) Lỗi lộ muộn: thiếu đăng ký chỉ nổ lúc dòng GetService chạy (có thể là 3 giờ sáng), trong khi `ValidateOnBuild` chỉ kiểm đồ thị constructor đã đăng ký lúc build nên không thấy lời gọi nằm trong thân hàm.\n"
					"3) Dễ gây captive dependency: resolve từ provider GỐC rồi cache kết quả thì service Scoped bị nâng lên sống như Singleton."
				),
				"fact": "Ngoại lệ có chủ đích: `IServiceScopeFactory` trong BackgroundService hoặc middleware framework, nơi bạn thật sự cần tạo scope mới và chấp nhận mình đang làm việc của container.",
				"takeaway": "Khai báo dependency ở constructor; chỉ dùng IServiceScopeFactory khi cần tạo scope cho từng đơn vị việc.",
			},
		],
	},
	{
		"id": "dn_x_di_dispose",
		"level": "mid",
		"title": "IDisposable & ai chịu trách nhiệm Dispose trong DI container",
		"steps": [
			{
				"tag": "Bản chất",
				"heading": "Quy tắc sở hữu: container dispose cái nó TẠO ra",
				"body": "Container gọi `Dispose` (hoặc `DisposeAsync`) cho mọi `IDisposable` do chính nó tạo, vào lúc scope hoặc container kết thúc. Hệ quả: (1) service lấy từ container thì KHÔNG tự Dispose, nếu bạn Dispose thì người dùng khác trong cùng scope nhận đối tượng đã chết; (2) instance bạn tự `new` rồi đăng ký bằng `AddSingleton(new Foo())` thì container KHÔNG dispose, bạn tự chịu trách nhiệm; (3) singleton được dispose khi host tắt.",
				"code": "// container tạo -> container dispose\nbuilder.Services.AddSingleton<Foo>();\n// bạn tạo -> bạn dispose\nbuilder.Services.AddSingleton(new Foo());\n\nawait using var scope = scopes.CreateAsyncScope();\nvar db = scope.ServiceProvider.GetRequiredService<AppDb>();\n// hết khối: scope dispose AppDb, không gọi db.Dispose() thủ công",
				"takeaway": "Không Dispose service lấy từ DI; instance tự new rồi đăng ký thì tự dispose; ưu tiên `await using` cho scope.",
			},
			{
				"tag": "Bẫy",
				"heading": "Transient IDisposable resolve từ provider gốc: rò rỉ âm thầm",
				"body": "Container phải giữ tham chiếu tới mọi transient `IDisposable` nó tạo để dispose về sau. Nếu bạn resolve chúng từ provider GỐC (ví dụ `app.Services.GetRequiredService<T>()` trong vòng lặp của một BackgroundService), tham chiếu được giữ cho tới khi toàn bộ app tắt: GC không dọn được, bộ nhớ tăng đều. Cùng cơ chế với service Scoped bị resolve từ root: nó bị nâng thành singleton và chỉ được dispose lúc app dừng.",
				"diagram": (
					"Worker (singleton)\n"
					"  while (...) {\n"
					"    sp.GetRequiredService<Report>()   <- transient IDisposable\n"
					"  }                                    root giữ ref mãi\n"
					"Sửa: mỗi vòng  await using var scope = CreateAsyncScope()"
				),
				"fact": "Trong Blazor Server, transient IDisposable được container giữ suốt vòng đời circuit, nên tài liệu khuyên không dùng transient IDisposable ở đó.",
				"takeaway": "Việc lặp lại trong singleton phải tạo scope MỖI vòng và dispose scope; đừng resolve IDisposable từ root.",
			},
			{
				"tag": "Thực tế",
				"heading": "Sở hữu field: service inject vào KHÔNG phải của bạn",
				"body": "Một lớp nhận `HttpClient`, `AppDb` hay `ILogger` qua constructor chỉ MƯỢN chúng, nên không được Dispose trong `Dispose()` của mình. Lớp chỉ dispose những thứ nó tự tạo (một `CancellationTokenSource`, một `Timer`, một `SemaphoreSlim` do nó `new`). Với factory như `IDbContextFactory<T>`, người gọi tạo ra DbContext thì người gọi sở hữu và phải `await using`.",
				"takeaway": "Tự tạo thì tự dispose; được inject thì chỉ mượn. Với factory, ai gọi Create người đó dispose.",
			},
		],
	},
	{
		"id": "dn_x_options_validate",
		"level": "mid",
		"title": "Options Pattern: Validation, ValidateOnStart & chọn đúng interface",
		"steps": [
			{
				"tag": "Bản chất",
				"heading": "Ba tầng validate: DataAnnotations, Validate(lambda), IValidateOptions",
				"body": "Config sai là nguồn sự cố sau deploy rất hay gặp, nên hãy kiểm ngay khi bind. (1) `ValidateDataAnnotations()` dùng `[Required]`, `[Range]`, `[MinLength]` trên lớp options. (2) `.Validate(o => o.Port is > 0 and < 65536, \"Port sai\")` cho luật ngắn. (3) `IValidateOptions<T>` đăng ký vào DI khi luật cần service khác hoặc nhiều rule phức tạp. Thiếu `ValidateOnStart()` thì validation chạy lúc options được tạo lần đầu (khi có người đọc), tức có thể rất muộn sau khi app đã nhận traffic.",
				"code": "builder.Services.AddOptions<JwtOptions>()\n    .BindConfiguration(\"Jwt\")\n    .ValidateDataAnnotations()\n    .Validate(o => o.Key.Length >= 32, \"Jwt:Key quá ngắn\")\n    .ValidateOnStart();\n\npublic sealed class JwtOptions\n{\n    [Required, MinLength(1)] public string Issuer { get; init; } = \"\";\n    [Required] public string Key { get; init; } = \"\";\n}",
				"fact": "Theo tài liệu, validation chạy khi instance options được tạo lần đầu và chạy lại mỗi lần options được reload; hành vi chi tiết khi giá trị mới sau reload không hợp lệ: chưa xác minh.",
				"takeaway": "Luôn bind bằng AddOptions<T>().BindConfiguration(...).ValidateDataAnnotations().ValidateOnStart() để app chết sớm khi thiếu config.",
			},
			{
				"tag": "Bẫy",
				"heading": "[Required] không bắt được số nguyên bị thiếu",
				"body": "Với `int Port { get; set; }`, config thiếu khoá thì `Port = 0` (giá trị mặc định của kiểu), và `[Required]` vẫn đạt vì 0 không phải null. Muốn phân biệt 'thiếu' với 'cố ý 0', dùng `int?` kèm `[Required]`, hoặc dùng `[Range(1, 65535)]`. Tương tự `TimeSpan` mặc định là 00:00:00 sẽ qua `[Required]`. Một sai sót khác: gõ sai tên khoá (`ConnectionString` vs `ConnectionStrings`) không báo lỗi, chỉ thành giá trị mặc định.",
				"takeaway": "Dùng [Range] hoặc kiểu nullable cho số; validate cả giá trị hợp lý, không chỉ có hay không.",
			},
			{
				"tag": "Thực tế",
				"heading": "Chọn interface theo lifetime của consumer",
				"body": "`IOptions<T>` là singleton, không đổi sau khi đọc lần đầu. `IOptionsSnapshot<T>` là Scoped, đọc lại theo từng scope nên chỉ dùng được ở consumer Scoped hoặc Transient. `IOptionsMonitor<T>` là singleton, đọc giá trị hiện tại qua `CurrentValue` và có `OnChange`, nên tiêm được vào BẤT KỲ lifetime. Singleton hoặc BackgroundService cần config reload nóng: dùng `IOptionsMonitor<T>`.",
				"diagram": (
					"Consumer      | IOptions | Snapshot | Monitor\n"
					"Singleton     |   ok     |  LỖI/captive |  ok (hot)\n"
					"Scoped        |   ok     |   ok     |   ok\n"
					"Reload nóng   |   không  | mỗi scope|   có"
				),
				"takeaway": "Singleton/Worker cần reload: IOptionsMonitor; request-scoped muốn config mỗi request: IOptionsSnapshot.",
			},
		],
	},
	{
		"id": "dn_x_pipe_order",
		"level": "mid",
		"title": "Thứ tự Middleware chi tiết: Auth, CORS, RateLimiter & phần WebApplication tự thêm",
		"steps": [
			{
				"tag": "Bản chất",
				"heading": "Bản đồ thứ tự và vì sao từng vị trí có lý do",
				"body": "ExceptionHandler đặt đầu để bao được mọi middleware phía sau. Routing xác định endpoint trước khi các middleware cần biết endpoint (Authorization đọc metadata của endpoint, RateLimiter đọc `[EnableRateLimiting]`). CORS nằm trước Authentication/Authorization vì preflight `OPTIONS` không mang credentials và phải được CORS trả lời trước khi bị chặn 401. Tài liệu nói rõ: UseCors, UseAuthentication, UseAuthorization phải xuất hiện đúng thứ tự đó; UseRateLimiter phải đứng SAU UseRouting khi dùng API theo endpoint.",
				"code": "app.UseForwardedHeaders();\napp.UseExceptionHandler();\napp.UseHttpsRedirection();\napp.UseRouting();\napp.UseCors();\napp.UseAuthentication();\napp.UseAuthorization();\napp.UseRateLimiter();   // sau Routing nếu dùng RequireRateLimiting/attribute\napp.MapControllers();",
				"takeaway": "Học vị trí theo lý do: bao lỗi (Exception) -> chọn endpoint (Routing) -> preflight (CORS) -> danh tính (Authn) -> quyền (Authz) -> giới hạn tải.",
			},
			{
				"tag": "Bẫy",
				"heading": "WebApplication tự chèn UseRouting/UseAuthentication/UseAuthorization",
				"body": "Với `WebApplication` (minimal hosting), nếu code không gọi `UseRouting`, nó được thêm ngay sau đầu pipeline khi có endpoint. `UseAuthentication` được thêm NGAY SAU `UseRouting` nếu bạn không gọi và đã `AddAuthentication`; `UseAuthorization` tương tự. Middleware bạn thêm nằm giữa UseRouting và UseEndpoints. Hệ quả: bạn gọi `app.UseCors()` mà quên gọi tường minh Authentication/Authorization thì hai middleware kia được auto-thêm TRƯỚC CORS của bạn, preflight bị 401 mất header CORS. Tài liệu yêu cầu: nếu đã gọi UseCors thì phải gọi UseAuthentication và UseAuthorization tường minh sau nó.",
				"diagram": (
					"Bạn viết :  UseCors -> MapGet\n"
					"Thực chạy:  Routing -> Authn -> Authz -> UseCors -> Endpoint\n"
					"                               ^ preflight chết ở đây\n"
					"Sửa      :  Routing -> Cors -> Authn -> Authz -> Endpoint"
				),
				"fact": "Quy tắc an toàn: trong dự án thật luôn viết tường minh toàn bộ chuỗi Routing/Cors/Authentication/Authorization, đừng dựa vào phần tự chèn.",
				"takeaway": "Gọi UseCors thì phải gọi tường minh cả UseAuthentication và UseAuthorization sau nó.",
			},
			{
				"tag": "Thực tế",
				"heading": "Short-circuit và lỗi bị che thành 'CORS error'",
				"body": "Middleware nào trả response mà không gọi `next` là short-circuit: CORS (preflight), RateLimiter (429), Authentication challenge (401). Nếu middleware trả 401/429/500 chạy TRƯỚC CORS thì response đó không có header `Access-Control-Allow-Origin`, và trình duyệt chỉ hiển thị 'CORS error' che mất mã lỗi thật. Khi gặp lỗi CORS lạ, hãy gọi thử bằng curl (không chịu CORS) để thấy status thật.",
				"takeaway": "Lỗi CORS ở trình duyệt thường là triệu chứng của status thật (401/429/500) bị trả trước middleware CORS.",
			},
		],
	},
	{
		"id": "dn_x_filters_binding",
		"level": "mid",
		"title": "Middleware vs Filter, Model Binding & Validation (Controller và Minimal API)",
		"steps": [
			{
				"tag": "Bản chất",
				"heading": "Middleware thấy HTTP, Filter thấy action",
				"body": "Middleware bao quanh mọi request, trước cả routing/MVC, và chỉ biết `HttpContext`. Filter nằm TRONG MVC (hoặc endpoint), biết action, tham số đã bind, `ModelState` và result. Hệ quả có thật: exception filter KHÔNG chạy với lỗi ném ra trong middleware, trong routing hoặc trong lúc model binding. Vì vậy lỗi toàn cục nên bắt ở `UseExceptionHandler`/`IExceptionHandler`, còn filter dành cho chính sách theo action.",
				"diagram": (
					"Request -> [Middleware...] -> Routing -> Endpoint\n"
					"                               |\n"
					"             authz filter -> resource -> binding\n"
					"             -> action filter -> ACTION -> result filter\n"
					"exception filter: chỉ lỗi trong action/result"
				),
				"takeaway": "Chính sách cắt ngang HTTP (CORS, rate, correlation id): middleware. Cần ModelState/tham số/result: filter.",
			},
			{
				"tag": "Thực tế",
				"heading": "Validation: [ApiController] tự trả 400, Minimal API tự làm",
				"body": "Controller có `[ApiController]` tự trả HTTP 400 kèm `ValidationProblemDetails` khi ModelState không hợp lệ, không cần `if (!ModelState.IsValid)`. Minimal API không có attribute này; cách chủ động là `AddEndpointFilter` (từ .NET 7) kiểm tham số rồi `Results.ValidationProblem(...)`. Endpoint filter chạy FIFO phần trước `next` và FILO phần sau `next`, giống middleware thu nhỏ.",
				"code": "app.MapPost(\"/orders\", (CreateOrder req) => Results.Created(\"/orders/1\", req))\n   .AddEndpointFilter(async (ctx, next) =>\n   {\n       var req = ctx.GetArgument<CreateOrder>(0);\n       if (req.Qty <= 0)\n           return Results.ValidationProblem(new Dictionary<string, string[]>\n               { [\"qty\"] = [\"Qty phải > 0\"] });\n       return await next(ctx);\n   });",
				"fact": "Ở API công khai nên trả lỗi validate đồng nhất (ValidationProblemDetails/ProblemDetails) để client xử lý một kiểu duy nhất.",
				"takeaway": "[ApiController] lo 400 cho controller; Minimal API dùng endpoint filter hoặc kiểm thủ công.",
			},
			{
				"tag": "Why-Not",
				"heading": "Hỏi ngược: Sao không đổ hết logic chung vào middleware cho gọn?",
				"body": (
					"1) Middleware không biết endpoint nào đang chạy ở các vị trí trước routing, nên không áp chính sách theo action được và không đọc được tham số đã bind.\n"
					"2) Mọi request tốn thêm một lớp, kể cả file tĩnh/health check không cần chính sách đó.\n"
					"3) Middleware convention là singleton nên muốn dùng service Scoped phải truyền qua InvokeAsync; filter được tạo theo request và nhận DI thoải mái hơn."
				),
				"fact": "Ngoại lệ: những thứ phải áp lên TOÀN BỘ request kể cả lỗi 404/preflight (forwarded headers, correlation id, exception handler) thì đúng chỗ là middleware.",
				"takeaway": "Chọn nơi đặt logic theo thứ nó cần biết: chỉ HttpContext thì middleware; cần action/model thì filter.",
			},
		],
	},
	{
		"id": "dn_x_config_layers",
		"level": "mid",
		"title": "Configuration: thứ tự providers, secrets, env var & reload",
		"steps": [
			{
				"tag": "Bản chất",
				"heading": "Cấu hình xếp lớp: nguồn nạp SAU thắng",
				"body": "Mặc định của `WebApplication.CreateBuilder`, từ thấp tới cao: `appsettings.json` < `appsettings.{Environment}.json` < user secrets (chỉ khi môi trường Development) < biến môi trường < tham số dòng lệnh. Biến môi trường dùng `__` thay cho `:` (`Jwt__Issuer` ứng với `Jwt:Issuer`). Biến có tiền tố `ASPNETCORE_` hoặc `DOTNET_` thuộc cấu hình host, không nằm trong provider biến môi trường của ứng dụng.",
				"diagram": (
					"thắng ▲  command-line   --Jwt:Issuer=x\n"
					"       │  env vars       Jwt__Issuer=x\n"
					"       │  user secrets   (chỉ Development)\n"
					"       │  appsettings.{Env}.json\n"
					"thua   │  appsettings.json"
				),
				"takeaway": "Ghi nhớ: dòng lệnh > env var > secrets > appsettings.{Env} > appsettings; `__` là dấu `:` trong tên env var.",
			},
			{
				"tag": "Thực tế",
				"heading": "Secret, môi trường và reload khi chạy trên Kubernetes",
				"body": "Không commit secret vào `appsettings.*.json`. Máy dev dùng user secrets (không nằm trong repo, và chỉ được nạp ở Development). Production lấy secret từ env var hoặc file mount do ConfigMap/Secret của nền tảng cấp. File `appsettings*.json` mặc định bật `reloadOnChange` nên sửa file là có hiệu lực; còn biến môi trường được gắn lúc tiến trình khởi động nên đổi env thì pod phải restart, không có reload nóng.",
				"fact": "Muốn đổi cấu hình không cần restart thì dùng `IOptionsMonitor<T>` kết hợp nguồn có hỗ trợ reload (file mount), không dùng IOptions<T>.",
				"takeaway": "Secret nằm ngoài repo (user secrets/env/secret store); env var cần restart pod, file mount mới reload nóng.",
			},
			{
				"tag": "Bẫy",
				"heading": "Sai tên khoá không báo lỗi, chỉ ra giá trị mặc định",
				"body": "`builder.Configuration[\"Jwt:Isuer\"]` (gõ sai) trả `null` chứ không ném lỗi; `GetValue<int>(\"Port\")` thiếu khoá trả 0. Hai cách chống: bind vào lớp options kèm validate rồi `ValidateOnStart()` để app chết ngay lúc khởi động; và đặt `ASPNETCORE_ENVIRONMENT` đúng, vì sai môi trường nghĩa là nạp sai file `appsettings.{Environment}.json` và sai luôn việc user secrets có được nạp hay không.",
				"takeaway": "Đừng đọc config rải rác bằng chuỗi khoá; bind một lần, validate khi khởi động.",
			},
		],
	},
	{
		"id": "dn_x_health_ops",
		"level": "mid",
		"title": "Health Checks (ready/live), ShutdownTimeout, Rate Limiting & ProblemDetails",
		"steps": [
			{
				"tag": "Bản chất",
				"heading": "Readiness khác Liveness: đừng để DB chết làm restart cả đàn pod",
				"body": "Liveness trả lời 'tiến trình còn sống không', chỉ nên kiểm chính app (không kiểm phụ thuộc ngoài). Readiness trả lời 'sẵn sàng nhận traffic chưa', kiểm DB, cache, migration. Nếu liveness kiểm DB và DB chậm một lúc, Kubernetes restart mọi pod cùng lúc, thêm tải kết nối lên DB đang yếu. Tài liệu mẫu: readiness lọc check theo tag `ready`, liveness trả `Predicate = _ => false` (không chạy check nào, chỉ xác nhận process trả lời).",
				"code": "builder.Services.AddHealthChecks()\n    .AddCheck<DbCheck>(\"db\", tags: new[] { \"ready\" });\n\napp.MapHealthChecks(\"/healthz/ready\", new HealthCheckOptions\n{\n    Predicate = c => c.Tags.Contains(\"ready\")\n});\napp.MapHealthChecks(\"/healthz/live\", new HealthCheckOptions\n{\n    Predicate = _ => false\n});",
				"takeaway": "Liveness chỉ kiểm process; readiness kiểm phụ thuộc. Đừng đưa DB vào liveness probe.",
			},
			{
				"tag": "Thực tế",
				"heading": "ShutdownTimeout, thứ tự stop và rate limiting",
				"body": "Từ .NET 6, `HostOptions.ShutdownTimeout` mặc định 30 giây (trước đó 5 giây). Hosted services dừng theo thứ tự ĐẢO của lúc đăng ký, trừ khi bật `ServicesStopConcurrently`. Khi hết timeout, service chưa xong vẫn bị tắt dù đang chạy dở, nên `ExecuteAsync` phải tôn trọng token. Rate limiting middleware (.NET 7+) từ chối sớm bằng 429; muốn trả `Retry-After` hãy xử lý trong `OnRejected`. Nên đặt `ShutdownTimeout` nhỏ hơn `terminationGracePeriodSeconds` của pod để host kịp dừng trước khi bị SIGKILL.",
				"fact": "ShutdownTimeout là thời gian chờ HOST dừng; terminationGracePeriodSeconds là thời gian Kubernetes chờ TIẾN TRÌNH trước khi SIGKILL. Hai con số khác nhau, cần đặt cho khớp.",
				"takeaway": "Đặt ShutdownTimeout < terminationGracePeriodSeconds, và mọi worker phải trả về khi stoppingToken bị huỷ.",
			},
			{
				"tag": "Nâng cao",
				"heading": "ProblemDetails: một dạng lỗi duy nhất cho mọi tầng",
				"body": "`AddProblemDetails()` cho phép exception handler, status code 4xx/5xx không có body và validation cùng trả chuẩn RFC 9457 (`type`, `title`, `status`, `detail`, `traceId`). Giá trị lớn nhất là client chỉ cần một đường xử lý lỗi và log correlation theo `traceId`. Đừng trả stack trace ở production; chi tiết nằm ở log, response chỉ mang traceId để đối chiếu.",
				"takeaway": "AddProblemDetails + exception handler + rate limiter OnRejected cùng dùng một dạng lỗi, kèm traceId, không lộ stack trace.",
			},
		],
	},
]

SHORTS = [
	{"id": "dnx1", "title": "Keyed Services (.NET 8)", "core": "Đăng ký nhiều implementation cùng interface bằng key, nhận bằng [FromKeyedServices(key)].", "analogy": "Tủ khoá có nhãn tên: lấy đúng ngăn email hay sms thay vì mở cả tủ rồi tự lọc.", "one_liner": "AddKeyed*<T, Impl>(key) + [FromKeyedServices(key)] thay cho IEnumerable tự lọc hoặc IServiceProvider."},
	{"id": "dnx2", "title": "Ai Dispose service trong DI?", "core": "Container dispose cái nó tạo; instance tự new rồi đăng ký thì không; service lấy từ DI không tự Dispose.", "analogy": "Thuê xe của hãng thì hãng thu hồi; xe bạn mang tới gửi thì bạn tự đem về.", "one_liner": "Transient IDisposable resolve từ root bị giữ tới lúc app tắt; việc lặp trong singleton phải CreateAsyncScope mỗi vòng."},
	{"id": "dnx3", "title": "Config: nạp sau thắng", "core": "appsettings.json < appsettings.{Env} < user secrets (Development) < env var < command-line.", "analogy": "Tờ giấy dán đè lên tờ trước: tờ dán sau cùng che chữ của các tờ phía dưới.", "one_liner": "Biến môi trường dùng __ thay cho :; env var không reload nóng, file mount thì có."},
	{"id": "dnx4", "title": "CORS phải trước Auth", "core": "Preflight OPTIONS không mang credentials; nếu Auth chặn trước thì response 401 thiếu header CORS.", "analogy": "Nhân viên lễ tân hỏi 'tôi vào được không' phải trả lời trước khi bảo vệ soát thẻ.", "one_liner": "UseRouting -> UseCors -> UseAuthentication -> UseAuthorization; gọi UseCors thì phải gọi tường minh hai cái sau."},
	{"id": "dnx5", "title": "ValidateOnStart cho options", "core": "Không có ValidateOnStart thì options chỉ được validate lúc có người đọc lần đầu, có thể rất muộn.", "analogy": "Kiểm tra xe trước khi xuất bến thay vì phát hiện hết xăng giữa đường.", "one_liner": "AddOptions<T>().BindConfiguration(..).ValidateDataAnnotations().ValidateOnStart() để thiếu config thì app chết ngay lúc khởi động."},
]

FACTS = [
	{"kind": "FACT", "title": "UseRateLimiter đứng sau UseRouting khi dùng theo endpoint", "body": "Nếu dùng `RequireRateLimiting(\"policy\")` hoặc `[EnableRateLimiting]`, middleware phải đứng sau `UseRouting` vì nó cần biết endpoint. Chỉ dùng limiter toàn cục thì có thể đứng trước routing.", "tip": "Đặt cạnh UseAuthorization và giữ thứ tự tường minh, đừng dựa vào phần WebApplication tự chèn."},
	{"kind": "TIP", "title": "Liveness không nên kiểm DB", "body": "Liveness chỉ xác nhận process còn trả lời (`Predicate = _ => false`). Gắn DB vào liveness thì lúc DB chậm, mọi pod bị restart cùng lúc và kéo thêm tải kết nối lên DB.", "tip": "Tách /healthz/live và /healthz/ready; readiness mới kiểm DB/cache."},
]

QUIZZES = [
	{
		"id": "qz_x_singleton_factory",
		"topic": T_DI,
		"q": "Singleton `PriceCache` cần nạp lại giá từ DB mỗi 5 phút. Cách nào vừa đúng vòng đời vừa an toàn luồng?",
		"options": [
			"Inject `IDbContextFactory<AppDb>` vào singleton, mỗi lần nạp tạo `await using var db = await factory.CreateDbContextAsync(ct)`",
			"Inject `AppDb` (Scoped) vào constructor singleton rồi bọc mọi truy cập bằng `SemaphoreSlim` để hai luồng không dùng chung một lúc",
			"Đăng ký `AddSingleton<AppDb>()` để cache và các service khác dùng chung một DbContext với ChangeTracker nhất quán",
			"Gọi `app.Services.GetRequiredService<AppDb>()` trong constructor singleton vì provider gốc luôn tạo mới một instance mỗi lần gọi",
		],
		"answer": 0,
		"explain": "Factory tạo DbContext ngắn hạn cho mỗi lần nạp và người gọi dispose nó, nên không có captive dependency. Khoá quanh một DbContext vẫn giữ tracker phình và dữ liệu cũ. Resolve Scoped từ provider gốc nâng nó thành singleton, không phải 'luôn tạo mới'.",
	},
	{
		"id": "qz_x_dispose_owner",
		"topic": T_DI,
		"q": "Lớp `Exporter` nhận `HttpClient` qua constructor và tự `new CancellationTokenSource()`. Trong `Dispose()` của Exporter nên làm gì?",
		"options": [
			"Chỉ Dispose `CancellationTokenSource` vì lớp tự tạo ra nó; `HttpClient` là đối tượng mượn do DI/factory quản lý",
			"Dispose cả `HttpClient` lẫn `CancellationTokenSource`, vì mọi IDisposable nằm trong field đều thuộc trách nhiệm của lớp chứa",
			"Không Dispose gì, vì GC sẽ gọi finalizer của `CancellationTokenSource` và giải phóng timer nội bộ ngay khi lớp bị thu hồi",
			"Chỉ Dispose `HttpClient` vì nó giữ socket, còn `CancellationTokenSource` là đối tượng managed thuần nên bỏ qua cũng được",
		],
		"answer": 0,
		"explain": "Quy tắc sở hữu: ai tạo thì dispose, được inject thì chỉ mượn. Dispose HttpClient do DI cấp làm hỏng instance mà bên khác còn dùng. CancellationTokenSource có thể giữ timer/đăng ký callback nên cần Dispose chủ động, không nên chờ GC.",
	},
	{
		"id": "qz_x_ratelimit_order",
		"topic": T_PIPE,
		"q": "Program.cs gọi `app.UseRateLimiter()` rồi mới `app.UseRouting()`. Attribute `[EnableRateLimiting(\"api\")]` trên controller không có tác dụng. Vì sao?",
		"options": [
			"Limiter theo endpoint cần biết endpoint đã khớp, mà routing chưa chạy tại thời điểm đó nên không thấy metadata của attribute",
			"Policy phải đăng ký bằng `AddSingleton<RateLimiter>()`, còn `AddRateLimiter` chỉ phục vụ cho limiter toàn cục không dùng attribute",
			"Attribute chỉ có hiệu lực với Minimal API, còn controller phải dùng một `IActionFilter` riêng để áp giới hạn tải theo từng action",
			"`UseRateLimiter` bắt buộc đứng sau `MapControllers()` vì middleware của endpoint chỉ được kích hoạt sau khi toàn bộ route đã map",
		],
		"answer": 0,
		"explain": "Theo tài liệu, UseRateLimiter phải nằm sau UseRouting khi dùng API theo endpoint như [EnableRateLimiting] hoặc RequireRateLimiting. Limiter toàn cục thì có thể đứng trước routing. Attribute dùng được cho cả controller lẫn Minimal API.",
	},
	{
		"id": "qz_x_env_underscore",
		"topic": T_PIPE,
		"q": "Pod đặt env var `ConnectionStrings_Default` (một gạch dưới) nhưng app vẫn dùng chuỗi trong `appsettings.Production.json`. Giải thích đúng?",
		"options": [
			"Chỉ `__` (hai gạch dưới) được ánh xạ thành `:`, nên biến thành khoá `ConnectionStrings_Default` chứ không phải `ConnectionStrings:Default`",
			"`appsettings.Production.json` được nạp sau biến môi trường nên giá trị trong file luôn ghi đè lên mọi giá trị của biến môi trường",
			"Biến môi trường chỉ được provider đọc khi `ASPNETCORE_ENVIRONMENT=Development`, còn Production bỏ qua hoàn toàn các biến môi trường",
			"Kubernetes Secret lưu dạng base64 và .NET không giải mã được nên chuỗi từ biến môi trường bị hỏng rồi bị bỏ qua mà không báo lỗi",
		],
		"answer": 0,
		"explain": "Quy ước tên: `__` trong env var tương ứng `:` của khoá cấu hình. Biến một gạch dưới tạo khoá khác nên không ghi đè khoá thật. Về ưu tiên, env var thắng appsettings; Secret được kubelet giải mã trước khi gắn vào env.",
	},
]

TWISTS = [
	{
		"id": "tw_x_transient_root_leak",
		"topic": T_DI,
		"scenario": "BackgroundService chạy vòng lặp mỗi giây, lấy `IReportBuilder` (Transient, implements IDisposable) bằng `IServiceProvider` gốc được inject. Sau 2 ngày RAM tăng đều, gcdump thấy hàng triệu `ReportBuilder` còn sống.",
		"options": [
			"Container giữ mọi transient IDisposable resolve từ provider gốc tới khi app tắt; dùng `CreateAsyncScope()` mỗi vòng",
			"ReportBuilder có finalizer nên GC Gen 2 thu hồi chậm; thêm một lệnh `GC.Collect()` mỗi phút trong worker là đủ để bộ nhớ ổn định",
			"Đăng ký factory `AddTransient<IReportBuilder>(sp => new ReportBuilder())` sẽ tắt cơ chế theo dõi của container nên hết rò rỉ",
			"Container tự Dispose transient khi biến cục bộ ra khỏi phạm vi nên rò rỉ phát sinh từ state machine async, cần `ConfigureAwait(false)`",
		],
		"answer": 0,
		"why": "Container phải giữ tham chiếu tới transient IDisposable do nó tạo để dispose về sau, và provider gốc chỉ dispose khi host tắt. Factory delegate vẫn bị theo dõi như thường. GC.Collect không giải phóng được thứ còn được tham chiếu. ConfigureAwait không liên quan.",
		"interview_say": "Việc lặp trong singleton phải tạo scope cho mỗi vòng (`await using var scope = scopes.CreateAsyncScope()`), resolve trong scope rồi để scope dispose; dùng gcdump/gcroot để chứng minh root là container.",
	},
	{
		"id": "tw_x_cors_after_auth",
		"topic": T_PIPE,
		"scenario": "SPA ở domain khác gọi API: GET không token chạy được, nhưng POST có header `Authorization` báo lỗi CORS trong console; tab Network thấy request OPTIONS trả 401. Program.cs: `UseAuthentication(); UseAuthorization(); UseCors(); MapControllers();`.",
		"options": [
			"UseCors đứng sau Authentication/Authorization nên preflight OPTIONS bị chặn 401 trước khi CORS kịp trả header; đưa UseCors lên trước hai middleware đó",
			"Policy CORS đang chặn origin của SPA nên 401; thêm `AllowAnyOrigin()` vào policy sẽ sửa được cả preflight lẫn request chính có credentials",
			"Preflight dùng HTTP thường nên bị chặn ở bước chuyển hướng HTTPS; cần gọi `UseHttpsRedirection()` trước `UseRouting()` để OPTIONS đi trót lọt",
			"Token JWT thiếu claim `aud` nên Authentication từ chối request; đặt `ValidateAudience = false` thì cả OPTIONS lẫn POST đều được chấp nhận",
		],
		"answer": 0,
		"why": "Preflight OPTIONS không mang Authorization; nếu Authorization chạy trước CORS thì endpoint yêu cầu quyền trả 401 và response không có header Access-Control-Allow-*, trình duyệt báo 'CORS error'. AllowAnyOrigin không sửa thứ tự. Lỗi chỉ ở OPTIONS chứ không ở GET nên không phải do token.",
		"interview_say": "Thứ tự chuẩn: UseRouting, UseCors, UseAuthentication, UseAuthorization. Gọi curl -X OPTIONS với header Origin để thấy status thật; viết integration test cho preflight để lần refactor sau không làm hỏng.",
	},
]

WHYNOTS = [
	{
		"id": "wn_x_addsingleton_instance",
		"topic": T_DI,
		"tag": "DI",
		"q": "Tại sao không cứ `AddSingleton(new Foo(...))` cho nhanh mà phải để container tự tạo?",
		"physics": "Khi bạn `new` trước, container không hề biết Foo cần gì nên không nối được dependency, không áp được ValidateOnBuild lên đồ thị của nó, và KHÔNG dispose instance đó (tài liệu: framework không dispose dịch vụ do bạn tạo). Nếu Foo cần Scoped hay service khác, bạn phải tự dựng lúc đăng ký, trước khi container tồn tại.",
		"senior": "Dùng `AddSingleton<Foo>()` để container tạo và dispose, hoặc overload factory `AddSingleton(sp => new Foo(sp.GetRequiredService<IBar>()))` khi cần tham số phức tạp. Foo vẫn được container theo dõi vòng đời.",
		"exception": "Instance thuần dữ liệu bất biến hoặc test double có sẵn trong test thì `AddSingleton(instance)` hợp lý; nếu nó là IDisposable bạn tự dispose.",
	},
	{
		"id": "wn_x_authz_first",
		"topic": T_PIPE,
		"tag": "Pipeline",
		"q": "Tại sao không đặt `UseAuthorization()` lên đầu pipeline để chặn request lạ sớm nhất?",
		"physics": "Authorization cần hai thứ chưa có ở đầu pipeline: danh tính do Authentication dựng nên `HttpContext.User`, và endpoint đã được Routing chọn để đọc metadata `[Authorize]`. Đặt sớm thì User luôn rỗng, mọi request (cả preflight CORS, health check) nhận 401/403 hoặc quyền bị đánh giá sai.",
		"senior": "Chặn sớm bằng thứ không cần danh tính: rate limiting toàn cục, giới hạn kích thước body ở Kestrel, allow-list ở ingress/WAF. Giữ chuỗi Routing, CORS, Authentication, Authorization đúng thứ tự.",
		"exception": "Bộ lọc IP đơn giản chỉ dựa địa chỉ nguồn có thể là middleware đầu pipeline vì không cần danh tính người dùng.",
	},
	{
		"id": "wn_x_secret_appsettings",
		"topic": T_PIPE,
		"tag": "Config",
		"q": "Tại sao không để secret (connection string, JWT key) trong `appsettings.Production.json` cho tiện deploy?",
		"physics": "File nằm trong repo và trong image nên ai có quyền pull image hoặc đọc lịch sử git đều thấy secret; xoay (rotate) secret phải build lại và deploy lại image. Secret lộ một lần thì phải coi như đã lộ vĩnh viễn trong lịch sử.",
		"senior": "Dev dùng user secrets (chỉ nạp ở Development), production nạp qua biến môi trường hoặc file mount từ secret store của nền tảng, đặt tên theo `Section__Key`. Bind vào options và `ValidateOnStart()` để thiếu secret thì pod không lên.",
		"exception": "Giá trị không bí mật như URL công khai, feature flag, mức log có thể để trong appsettings để review qua PR.",
	},
]

INTERVIEWS = [
	{
		"id": "iv_x_di_design_notifier",
		"topic": T_DI,
		"q": "Thiết kế DI cho `NotificationService`: chọn gateway Email/Sms/Push theo `channel` lúc runtime, có cache singleton và một worker cần DbContext. Bạn chọn lifetime, keyed hay factory, và ngăn captive dependency thế nào?",
		"rubric": [
			("Chọn implementation theo key: keyed services hoặc factory nhỏ", ["keyed services", "fromkeyedservices", "addkeyedsingleton", "getrequiredkeyedservice", "factory", "strategy"]),
			("Không dùng service locator, khai báo dependency ở constructor", ["service locator", "iserviceprovider", "constructor injection", "dependency ẩn", "dễ test"]),
			("Vòng đời đúng và tránh captive dependency", ["captive dependency", "iservicescopefactory", "idbcontextfactory", "createasyncscope", "scoped", "singleton"]),
			("Kiểm tra tự động bằng validation của container", ["validatescopes", "validateonbuild", "bắt lỗi sớm", "test khởi động", "build provider"]),
		],
		"model_answer": "Tôi đăng ký từng gateway bằng AddKeyedSingleton theo key (enum hoặc chuỗi) và có một NotificationService nhận qua [FromKeyedServices] hoặc một factory nhỏ có switch rõ ràng, thay vì inject IServiceProvider vì service locator giấu dependency và lỗi thiếu đăng ký chỉ lộ lúc chạy. Cache là singleton nên không giữ DbContext: dùng IDbContextFactory hoặc IServiceScopeFactory, tạo scope hoặc context cho từng lần nạp và dispose ngay. Worker tạo CreateAsyncScope mỗi vòng. Để chặn captive dependency, bật ValidateScopes và ValidateOnBuild ở cả CI, kèm một test khởi động build provider và resolve các service chính.",
	},
	{
		"id": "iv_x_config_k8s_design",
		"topic": T_PIPE,
		"q": "Service chạy trên Kubernetes với dev/staging/prod: bạn nạp cấu hình và secret thế nào để không phải build lại image khi đổi cấu hình, và để config sai thì pod không nhận traffic?",
		"rubric": [
			("Thứ tự ưu tiên của các configuration provider", ["appsettings.production", "user secrets", "environment variables", "biến môi trường", "command-line", "ưu tiên"]),
			("Secret nằm ngoài repo và image", ["user secrets", "secret store", "configmap", "kubernetes secret", "key vault", "không commit"]),
			("Validate lúc khởi động để fail sớm", ["validateonstart", "validatedataannotations", "ivalidateoptions", "optionsvalidationexception", "fail fast", "bind"]),
			("Reload cấu hình và vai trò của IOptionsMonitor", ["ioptionsmonitor", "reloadonchange", "onchange", "ioptionssnapshot", "restart pod", "file mount"]),
			("Readiness chặn traffic khi chưa sẵn sàng", ["readiness", "liveness", "healthz", "predicate", "startup probe"]),
		],
		"model_answer": "Một image duy nhất cho mọi môi trường; khác biệt nằm ở cấu hình. Mặc định appsettings.json, rồi appsettings.{Environment}.json, user secrets (chỉ Development), biến môi trường, cuối cùng command-line; nguồn sau thắng. Trên Kubernetes tôi truyền giá trị qua ConfigMap và Secret dạng biến môi trường tên Section__Key hoặc file mount, tuyệt đối không commit secret. Mọi cấu hình quan trọng bind vào options với ValidateDataAnnotations và ValidateOnStart để thiếu hoặc sai thì app chết ngay lúc khởi động, kèm readiness probe để pod chưa sẵn sàng không nhận traffic. Biến môi trường cần restart pod; muốn reload nóng thì dùng file mount cùng IOptionsMonitor.",
	},
	{
		"id": "iv_x_pipeline_regression",
		"topic": T_PIPE,
		"q": "Sau một PR sửa Program.cs, QA báo endpoint admin gọi không có token vẫn trả 200 ở staging và frontend lỗi CORS ở request có Authorization. Bạn điều tra và phòng ngừa thế nào?",
		"rubric": [
			("Nghi ngờ thứ tự middleware và phần WebApplication tự chèn", ["thứ tự middleware", "userouting", "usecors", "useauthentication", "useauthorization", "tự động thêm"]),
			("Nhánh pipeline hoặc middleware short-circuit bỏ qua auth", ["app.map", "usewhen", "branch", "short-circuit", "allowanonymous", "fallbackpolicy"]),
			("Phân tích preflight và status thật", ["preflight", "access-control-allow-origin", "curl", "options", "mã trạng thái"]),
			("Phòng ngừa bằng test tích hợp", ["webapplicationfactory", "integration test", "test tích hợp", "smoke test", "requireauthorization"]),
		],
		"model_answer": "Tôi đọc diff của Program.cs đầu tiên: thứ tự phải là ExceptionHandler, Routing, Cors, Authentication, Authorization, rồi endpoint. Cần tìm xem PR có thêm app.Map hoặc UseWhen tạo nhánh pipeline riêng không đi qua Authentication/Authorization, một middleware tự trả response theo tiền tố đường dẫn, hay AllowAnonymous/thiếu RequireAuthorization trên nhóm admin. WebApplication cũng tự chèn Authentication/Authorization ngay sau Routing, nên UseCors tự gọi có thể bị chạy sau. Tôi tái hiện bằng curl cả OPTIONS lẫn request thật để xem status và header Access-Control-Allow-Origin. Phòng ngừa: đặt FallbackPolicy yêu cầu đăng nhập, rồi viết integration test bằng WebApplicationFactory gọi endpoint không token mong đợi 401 và preflight mong đợi có header CORS.",
	},
]

DRILLS = [
	{
		"id": "td_x_di_read",
		"topic": T_DI,
		"title": "Đọc đăng ký DI & tìm lỗi vòng đời",
		"summary": "Captive qua ICurrentUser, scope trong worker, instance tự new, Func<T>, ValidateOnBuild",
		"questions": [
			{
				"id": "td_x_di_1",
				"q": "ValidateScopes đang tắt (Production). Hậu quả nghiêm trọng nhất của đăng ký dưới đây là gì?",
				"code": "builder.Services.AddScoped<ICurrentUser, HttpCurrentUser>();   // đọc HttpContext.User\nbuilder.Services.AddSingleton<IOrderService, OrderService>();\n\npublic sealed class OrderService(ICurrentUser user) : IOrderService\n{\n    public Task<List<Order>> MineAsync(CancellationToken ct) =>\n        repo.ListAsync(user.Id, ct);\n}",
				"options": [
					"`ICurrentUser` của request đầu tiên bị giữ mãi nên các request sau có thể đọc dữ liệu của người dùng trước: rò rỉ chéo người dùng",
					"`OrderService` bị tạo lại ở mỗi request vì phụ thuộc Scoped nên mất lợi thế singleton nhưng dữ liệu trả về vẫn đúng người dùng",
					"Lần resolve đầu tiên ném `InvalidOperationException` ở Production vì container luôn từ chối singleton phụ thuộc vào service Scoped",
					"`ICurrentUser` tự được hạ xuống Transient nên mỗi lần gọi `MineAsync` đều đọc lại HttpContext và cho ra danh tính đúng của request",
				],
				"answer": 0,
				"explain": "Khi không bật ValidateScopes, container không từ chối mà giữ instance Scoped đầu tiên bên trong singleton (captive dependency). Lỗi này vừa sai dữ liệu vừa là lỗ hổng bảo mật. Cách sửa: đăng ký OrderService Scoped, hoặc truyền user vào phương thức, và bật ValidateScopes ở CI.",
			},
			{
				"id": "td_x_di_2",
				"q": "Worker chạy nhiều ngày, thỉnh thoảng thấy dữ liệu cũ và RAM tăng. Lỗi nằm ở đâu?",
				"code": "protected override async Task ExecuteAsync(CancellationToken ct)\n{\n    await using var scope = scopes.CreateAsyncScope();\n    var db = scope.ServiceProvider.GetRequiredService<AppDb>();\n    while (!ct.IsCancellationRequested)\n    {\n        var due = await db.Jobs.Where(j => j.Due < DateTime.UtcNow).ToListAsync(ct);\n        foreach (var j in due) j.Status = \"Sent\";\n        await db.SaveChangesAsync(ct);\n        await Task.Delay(TimeSpan.FromMinutes(1), ct);\n    }\n}",
				"options": [
					"Scope và DbContext chỉ tạo một lần ngoài vòng lặp nên sống suốt đời worker; ChangeTracker phình và dữ liệu cũ, phải tạo scope MỖI vòng",
					"`CreateAsyncScope` không an toàn trong BackgroundService nên phải đổi thành `CreateScope()` đồng bộ để container dọn DbContext đúng lúc",
					"`Task.Delay` giữ chặt scope tới khi hết thời gian chờ nên worker cần `Task.Run` để tách DbContext ra khỏi luồng đang ngủ của vòng lặp",
					"`ToListAsync` luôn lưu kết quả vào cache của DbContext nên cần gọi `db.Dispose()` thủ công sau mỗi lần `SaveChangesAsync` hoàn tất",
				],
				"answer": 0,
				"explain": "Scope quyết định vòng đời của DbContext. Đặt nó ngoài while làm DbContext thành singleton thực tế: tracker giữ mọi entity đã đọc và không thấy thay đổi từ nơi khác. Sửa: đưa `await using var scope = ...` vào trong thân vòng lặp.",
			},
			{
				"id": "td_x_di_3",
				"q": "Khi host tắt, `S3FileStore.Dispose()` có được container gọi không?",
				"code": "public sealed class S3FileStore(S3Options o) : IFileStore, IDisposable\n{\n    private readonly S3Client _c = new(o);\n    public void Dispose() => _c.Dispose();\n}\n\nbuilder.Services.AddSingleton<IFileStore>(new S3FileStore(s3Options));",
				"options": [
					"Không: instance do bạn tự `new` rồi đăng ký nên container không sở hữu và không dispose; phải để container tạo hoặc tự dispose",
					"Có: container luôn gọi `Dispose()` cho mọi singleton khi host tắt, bất kể instance do container tạo hay do bạn truyền vào lúc đăng ký",
					"Có, nhưng chỉ khi gọi `ValidateOnBuild`, vì lúc đó container ghi nhớ mọi instance singleton để dọn dẹp về sau một cách chính xác",
					"Không: container chỉ dispose service Scoped và Transient, còn Singleton luôn bị bỏ mặc cho GC xử lý vì chúng sống tới hết tiến trình",
				],
				"answer": 0,
				"explain": "Tài liệu: container dispose những IDisposable nó TẠO RA; service tự tạo rồi đăng ký bằng `AddSingleton(instance)` thì developer chịu trách nhiệm dispose. Sửa: `AddSingleton<IFileStore, S3FileStore>()` hoặc overload factory `AddSingleton<IFileStore>(sp => new S3FileStore(...))`.",
			},
			{
				"id": "td_x_di_4",
				"q": "Chạy endpoint dùng `Exporter` thì ném lỗi. Nguyên nhân là gì?",
				"code": "builder.Services.AddScoped<IReportBuilder, ReportBuilder>();\nbuilder.Services.AddScoped<Exporter>();\n\npublic sealed class Exporter(Func<IReportBuilder> makeBuilder)\n{\n    public Report Build() => makeBuilder().Build();\n}",
				"options": [
					"Container Microsoft không tự cung cấp `Func<T>`; resolve Exporter ném InvalidOperationException do thiếu đăng ký",
					"`Func<T>` bị cấm trong service Scoped vì delegate giữ closure tới scope nên ValidateScopes chặn ngay từ lúc gọi `AddScoped<Exporter>()`",
					"`ReportBuilder` phải là Transient mới được bọc trong `Func<T>`, nên chỉ cần đổi `AddScoped` thành `AddTransient` là container tự sinh Func",
					"Exporter cần thêm `[FromServices]` trước tham số constructor để container nhận biết đây là delegate tạo instance theo yêu cầu",
				],
				"answer": 0,
				"explain": "MS.DI không tự động resolve Func<T> hay Lazy<T> (khác một số container bên thứ ba); phải đăng ký tường minh hoặc dùng factory có tên (IDbContextFactory, factory nghiệp vụ). Lưu ý: tự đăng ký `Func<T>` bằng IServiceProvider là biến thể service locator, cần cân nhắc.",
			},
			{
				"id": "td_x_di_5",
				"q": "Với đoạn cấu hình dưới đây, lỗi 'Unable to resolve service for type IPaymentGateway' xuất hiện khi nào?",
				"code": "builder.Host.UseDefaultServiceProvider(o =>\n{\n    o.ValidateScopes = true;\n    o.ValidateOnBuild = true;\n});\nbuilder.Services.AddScoped<IInvoiceService, InvoiceService>();\n// InvoiceService(IPaymentGateway gateway): IPaymentGateway CHƯA đăng ký\nvar app = builder.Build();",
				"options": [
					"Ngay tại `builder.Build()` nhờ ValidateOnBuild kiểm tra đồ thị constructor đã đăng ký, trước khi nhận request nào",
					"Chỉ khi request đầu tiên gọi endpoint dùng InvoiceService, vì container luôn resolve lười kể cả khi bật ValidateOnBuild",
					"Khi gọi `app.Run()`, vì ValidateScopes kiểm tra các đăng ký thiếu ngay trước khi Kestrel mở cổng lắng nghe",
					"Không bao giờ, vì với service Scoped thiếu dependency container sẽ truyền `null` vào constructor thay vì ném lỗi",
				],
				"answer": 0,
				"explain": "ValidateOnBuild kiểm tra mọi service đã đăng ký có thể được tạo (đủ dependency trong constructor) lúc build provider, nên thiếu đăng ký lộ ngay khi khởi động thay vì lúc khách gọi. Nó mặc định bật ở Development và tắt ở môi trường khác, nên cần bật tường minh ở CI.",
			},
		],
	},
	{
		"id": "td_x_pipe_read",
		"topic": T_PIPE,
		"title": "Đọc Program.cs & tìm lỗi pipeline",
		"summary": "Exception handler sai chỗ, UseCors và auth tự chèn, middleware dùng Scoped, endpoint filter, exception filter",
		"questions": [
			{
				"id": "td_x_pipe_1",
				"q": "TenantMiddleware ném exception khi tenant không tồn tại. Điều gì xảy ra với response?",
				"code": "app.UseMiddleware<TenantMiddleware>();\napp.UseExceptionHandler(\"/error\");\napp.UseRouting();\napp.UseAuthentication();\napp.UseAuthorization();\napp.MapControllers();",
				"options": [
					"Handler không bắt được vì nó chỉ bao các middleware đứng SAU nó; request kết thúc bằng 500 trống hoặc trang lỗi mặc định",
					"Exception được bắt bình thường vì `UseExceptionHandler` đăng ký sau vẫn gắn handler vào toàn bộ pipeline, kể cả các middleware đứng trước",
					"Exception biến thành 404 vì middleware lỗi trước khi routing chạy nên không có endpoint nào khớp để trả lỗi về cho client",
					"Exception được `ExceptionFilter` toàn cục của MVC bắt vì filter có phạm vi rộng hơn và xử lý cả lỗi của middleware viết tuỳ chỉnh",
				],
				"answer": 0,
				"explain": "Mỗi middleware chỉ bao được những gì chạy sau nó (mô hình ống lồng nhau). Muốn bắt lỗi của mọi middleware thì UseExceptionHandler phải đứng đầu. Exception filter của MVC cũng không thấy lỗi ném trong middleware.",
			},
			{
				"id": "td_x_pipe_2",
				"q": "Dự án đã `AddAuthentication` và `AddAuthorization`. Thứ tự thực chạy của đoạn dưới đây là gì?",
				"code": "builder.Services.AddAuthentication().AddJwtBearer();\nbuilder.Services.AddAuthorization();\nbuilder.Services.AddCors();\nvar app = builder.Build();\n\napp.UseCors();\napp.MapControllers();\napp.Run();",
				"options": [
					"Routing, Authentication, Authorization (tự chèn sau Routing), rồi mới tới UseCors của bạn, nên preflight có thể bị chặn 401 trước CORS",
					"UseCors chạy đầu tiên vì khai báo trước nhất, còn Authentication và Authorization được chèn sau `MapControllers()` ngay trước endpoint",
					"Authentication và Authorization không chạy vì chưa gọi tường minh, nên endpoint có `[Authorize]` vẫn cho mọi request đi qua",
					"Ứng dụng không khởi động vì thiếu `UseAuthentication()` làm `Build()` ném InvalidOperationException khi kiểm tra đồ thị middleware",
				],
				"answer": 0,
				"explain": "WebApplication tự thêm UseRouting đầu pipeline và, khi đã đăng ký dịch vụ tương ứng, tự thêm UseAuthentication/UseAuthorization ngay sau đó; middleware của bạn nằm sau. Tài liệu yêu cầu gọi UseCors thì phải gọi tường minh Authentication/Authorization sau nó.",
			},
			{
				"id": "td_x_pipe_3",
				"q": "Middleware dưới đây có vấn đề gì về vòng đời?",
				"code": "public sealed class AuditMiddleware(RequestDelegate next, AppDb db)\n{\n    public async Task InvokeAsync(HttpContext ctx)\n    {\n        db.Audits.Add(new Audit(ctx.Request.Path));\n        await db.SaveChangesAsync(ctx.RequestAborted);\n        await next(ctx);\n    }\n}\n\napp.UseMiddleware<AuditMiddleware>();",
				"options": [
					"Middleware theo convention được dựng một lần lúc khởi động nên `AppDb` Scoped ở constructor bị giữ như singleton; đưa AppDb vào `InvokeAsync`",
					"`AppDb` ở constructor không vấn đề gì vì container dựng lại middleware cho mỗi request nên DbContext luôn mới và đúng vòng đời Scoped",
					"Lỗi duy nhất là thiếu `await` trước `db.Audits.Add`, còn việc nhận `AppDb` ở constructor là cách chuẩn do tài liệu khuyến nghị",
					"`UseMiddleware<T>` chỉ cho phép constructor nhận `RequestDelegate`, thêm bất kỳ tham số nào khác sẽ làm ứng dụng không biên dịch được",
				],
				"answer": 0,
				"explain": "Middleware convention có vòng đời ứng dụng, nên service Scoped nhận ở constructor thành captive dependency (hoặc bị ném lỗi runtime). Cách sửa: nhận AppDb ở tham số của InvokeAsync, hoặc implement IMiddleware đăng ký Scoped để được tạo theo request.",
			},
			{
				"id": "td_x_pipe_4",
				"q": "Gọi `GET /x`, thứ tự dòng log in ra là gì?",
				"code": "app.MapGet(\"/x\", () => { Log(\"handler\"); return \"ok\"; })\n   .AddEndpointFilter(async (c, next) => { Log(\"A-before\"); var r = await next(c); Log(\"A-after\"); return r; })\n   .AddEndpointFilter(async (c, next) => { Log(\"B-before\"); var r = await next(c); Log(\"B-after\"); return r; });",
				"options": [
					"A-before, B-before, handler, B-after, A-after",
					"B-before, A-before, handler, A-after, B-after",
					"A-before, A-after, B-before, handler, B-after",
					"A-before, B-before, handler, A-after, B-after",
				],
				"answer": 0,
				"explain": "Tài liệu: phần code trước `next` chạy theo thứ tự khai báo (FIFO), phần sau `next` chạy theo thứ tự ngược (FILO), giống ống lồng của middleware: A bao ngoài, B bao trong, handler ở trong cùng.",
			},
			{
				"id": "td_x_pipe_5",
				"q": "Có `IExceptionFilter` đăng ký toàn cục trong MVC. Middleware xác thực tuỳ chỉnh ném `SecurityTokenException`. Điều gì xảy ra?",
				"code": "builder.Services.AddControllers(o => o.Filters.Add<ApiExceptionFilter>());\n\napp.UseMiddleware<CustomJwtMiddleware>();   // ném SecurityTokenException\napp.UseRouting();\napp.MapControllers();",
				"options": [
					"Filter không thấy lỗi này vì chỉ xử lý lỗi trong action hoặc result; lỗi middleware cần `UseExceptionHandler`",
					"Filter bắt được vì exception filter là lớp bảo vệ ngoài cùng của ứng dụng và bao luôn mọi middleware đứng trước routing",
					"Filter bắt được nhưng chỉ khi gọi `app.UseDeveloperExceptionPage()` để bật chế độ hiển thị chi tiết cho mọi exception của MVC",
					"Filter bắt được nếu đổi sang `IAsyncExceptionFilter` vì phiên bản đồng bộ không chạy được khi có middleware async trong pipeline",
				],
				"answer": 0,
				"explain": "Tài liệu về filters: exception filter không chạy với lỗi ném trong middleware, routing hoặc model binding. Lỗi toàn cục phải bắt ở UseExceptionHandler (đặt đầu pipeline), ví dụ qua IExceptionHandler và AddProblemDetails.",
			},
		],
	},
	{
		"id": "td_x_cfg_read",
		"topic": T_PIPE,
		"title": "Đọc config, options & log vận hành",
		"summary": "Thứ tự providers, user secrets, Configure không validate, liveness restart, ShutdownTimeout vs grace period",
		"questions": [
			{
				"id": "td_x_cfg_1",
				"q": "Chạy ở môi trường Production với các nguồn dưới đây, `Cache:TtlSeconds` có giá trị nào?",
				"code": "// appsettings.json:             { \"Cache\": { \"TtlSeconds\": 60 } }\n// appsettings.Production.json:  { \"Cache\": { \"TtlSeconds\": 300 } }\n// biến môi trường của pod:       Cache__TtlSeconds=30\n// lệnh chạy:                     dotnet app.dll --Cache:TtlSeconds=10",
				"options": [
					"10, vì tham số dòng lệnh là nguồn nạp sau cùng và ghi đè mọi nguồn còn lại kể cả biến môi trường",
					"30, vì biến môi trường của pod luôn là nguồn có độ ưu tiên cao nhất trong mọi trường hợp cấu hình",
					"300, vì file `appsettings.Production.json` được chọn theo môi trường và thắng mọi nguồn khác",
					"60, vì `appsettings.json` là nguồn gốc nên các nguồn khác chỉ được dùng khi khoá này bị thiếu",
				],
				"answer": 0,
				"explain": "Thứ tự từ thấp lên cao: appsettings.json, appsettings.{Environment}.json, user secrets (Development), biến môi trường, tham số dòng lệnh. Nguồn nạp sau thắng nên command-line (10) thắng env (30) và file (300, 60).",
			},
			{
				"id": "td_x_cfg_2",
				"q": "Dev dùng `dotnet user-secrets set Jwt:Key xxx` chạy tốt. Lên Staging (`ASPNETCORE_ENVIRONMENT=Staging`) thì `Jwt:Key` là null. Giải thích?",
				"code": "// máy dev:  ASPNETCORE_ENVIRONMENT=Development  -> Jwt:Key có giá trị\n// staging:   ASPNETCORE_ENVIRONMENT=Staging      -> builder.Configuration[\"Jwt:Key\"] == null\n// repo chỉ có appsettings.json (không chứa Jwt:Key)",
				"options": [
					"User secrets chỉ được nạp khi môi trường là Development; ở Staging phải cấp bằng biến môi trường hoặc secret store của nền tảng",
					"User secrets được mã hoá bằng khoá riêng của máy dev nên không thể giải mã trên máy khác, kể cả khi sao chép file secrets.json sang",
					"File `appsettings.Staging.json` được nạp sau nên xoá toàn bộ khoá do user secrets cấp, dù trong file đó không hề có khoá Jwt:Key",
					"User secrets chỉ đọc được khi chạy bằng `dotnet watch`, còn chạy bằng `dotnet app.dll` thì provider này bị tắt ở mọi môi trường",
				],
				"answer": 0,
				"explain": "Tài liệu: user secrets được nạp khi ứng dụng chạy ở môi trường Development. Chúng cũng không được mã hoá, chỉ nằm ngoài repo. Production/Staging nên dùng env var, file mount hoặc secret store, kèm ValidateOnStart để thiếu khoá thì app báo lỗi ngay.",
			},
			{
				"id": "td_x_cfg_3",
				"q": "Cấu hình thiếu hẳn mục `Smtp`. Điều gì xảy ra lúc khởi động với đoạn đăng ký sau?",
				"code": "builder.Services.Configure<SmtpOptions>(builder.Configuration.GetSection(\"Smtp\"));\n\npublic sealed class SmtpOptions\n{\n    [Required] public string Host { get; set; } = \"\";\n    [Range(1, 65535)] public int Port { get; set; }\n}",
				"options": [
					"App khởi động bình thường với Host rỗng và Port 0 vì `Configure` không validate; lỗi chỉ lộ ra khi gửi mail đầu tiên",
					"App dừng ngay với OptionsValidationException vì các attribute `[Required]` và `[Range]` luôn được kiểm tra khi bind options",
					"App dừng ngay với lỗi ConfigurationException vì `GetSection` trả về null khi section không tồn tại trong bất kỳ nguồn nào",
					"App chạy bình thường nhưng container tự điền Host và Port bằng giá trị từ `appsettings.Development.json` làm mặc định",
				],
				"answer": 0,
				"explain": "`Configure<T>` chỉ bind, không chạy DataAnnotations. Section thiếu cho ra đối tượng với giá trị mặc định của kiểu. Phải dùng `AddOptions<T>().BindConfiguration(\"Smtp\").ValidateDataAnnotations().ValidateOnStart()` để fail sớm.",
			},
			{
				"id": "td_x_cfg_4",
				"q": "Log dưới đây gợi nguyên nhân chính nào cho việc pod restart hàng loạt?",
				"code": "kubelet: Liveness probe failed: HTTP probe failed with statuscode: 503   (x3)\nkubelet: Container app failed liveness probe, will be restarted\napp: HealthCheck 'db' Unhealthy: timeout after 5s (Npgsql)\n\n// Program.cs\napp.MapHealthChecks(\"/healthz/live\");\napp.MapHealthChecks(\"/healthz/ready\");",
				"options": [
					"Liveness chạy mọi health check kể cả 'db' nên DB chậm làm 503 và mọi pod bị restart; nên dùng `Predicate = _ => false`",
					"Endpoint readiness thiếu tag `ready` nên Kubernetes không biết pod sẵn sàng và coi mọi pod là đã chết, dẫn tới restart toàn bộ",
					"Timeout 5 giây của Npgsql làm hỏng process của .NET nên container thoát và Kubernetes restart theo chính sách `restartPolicy`",
					"`MapHealthChecks` mặc định chỉ trả 200 khi mọi request trong hàng đợi hoàn tất, nên pod đông tải luôn bị coi là chết",
				],
				"answer": 0,
				"explain": "Cả hai endpoint đang chạy tất cả check, gồm 'db'. DB chậm thì liveness trả 503 và kubelet restart pod, làm tăng tải kết nối lên DB. Mẫu đúng: liveness `Predicate = _ => false`, readiness lọc theo tag `ready`.",
			},
			{
				"id": "td_x_cfg_5",
				"q": "Worker cần 45 giây để xử lý nốt việc dở khi tắt. Điều gì xảy ra với cấu hình dưới đây?",
				"code": "builder.Services.Configure<HostOptions>(o => o.ShutdownTimeout = TimeSpan.FromSeconds(60));\n\n# pod spec\nterminationGracePeriodSeconds: 30",
				"options": [
					"Sau khoảng 30 giây Kubernetes gửi SIGKILL nên host không đủ 60 giây; grace period phải lớn hơn ShutdownTimeout cộng preStop",
					"Host dùng đủ 60 giây vì ShutdownTimeout của .NET ghi đè terminationGracePeriodSeconds của Kubernetes khi tiến trình nhận SIGTERM",
					"Worker bị huỷ ngay sau 5 giây vì ShutdownTimeout chỉ có hiệu lực khi gọi `StopAsync` thủ công, không áp dụng khi nhận SIGTERM",
					"Kubernetes tự kéo dài grace period thành 60 giây khi phát hiện tiến trình vẫn còn xử lý request ở thời điểm hết 30 giây",
				],
				"answer": 0,
				"explain": "ShutdownTimeout (mặc định 30 giây từ .NET 6) là thời gian host chờ dừng; terminationGracePeriodSeconds là thời gian Kubernetes chờ rồi SIGKILL. Hai giá trị độc lập nên phải đặt khớp: grace period phải lớn hơn ShutdownTimeout và preStop.",
			},
		],
	},
]

DEEPS = [
	{
		"id": "cs_x_scoped_user_leak",
		"topic": T_DI,
		"level": "adv",
		"title": "Case Study: ICurrentUser (Scoped) bị Singleton giữ, dữ liệu rò rỉ chéo tenant",
		"sections": [
			("1. Bối cảnh và triệu chứng (số liệu minh hoạ)", "Hệ thống SaaS nhiều tenant. Sau đợt tối ưu hiệu năng, `PermissionService` được chuyển từ Scoped sang Singleton để giữ cache quyền trong bộ nhớ. Vài ngày sau, bộ phận hỗ trợ nhận các ticket kiểu 'tôi thấy hoá đơn của công ty khác' với tần suất thấp, không có quy luật, chỉ xuất hiện trên production và không tái hiện được trên máy dev. Log hiển thị vài truy vấn có `TenantId` khác với tenant trong token của request. Số ticket và tỉ lệ trong bài chỉ để minh hoạ; điểm quan trọng là sự cố này vừa sai dữ liệu vừa là sự cố bảo mật."),
			("2. Chẩn đoán: đọc gì, làm gì", "Bước 1: dừng việc đoán. Tái hiện bằng hai token của hai tenant khác nhau, gọi xen kẽ vài chục request bằng curl và so sánh `TenantId` trong response với token. Bước 2: thêm tạm một middleware chẩn đoán ghi `HttpContext.User` và `RuntimeHelpers.GetHashCode(currentUser)` của `ICurrentUser` được tiêm vào service; thấy mã băm KHÔNG đổi giữa các request, trong khi mỗi request đáng lẽ có một instance. Bước 3: đọc đăng ký DI, thấy `AddSingleton<IPermissionService, PermissionService>()` còn `PermissionService` nhận `ICurrentUser` (Scoped) ở constructor. Bước 4: bật `ValidateScopes = true` ở Staging, ứng dụng báo ngay 'Cannot consume scoped service ICurrentUser from singleton'. Bước 5: gcdump cho thấy `HttpCurrentUser` được tham chiếu từ gốc bởi chính PermissionService."),
			("3. Nguyên nhân gốc (cơ chế)", "ValidateScopes và ValidateOnBuild mặc định chỉ bật ở môi trường Development, còn Staging và Production không kiểm tra. Khi tắt, container KHÔNG từ chối mà resolve `ICurrentUser` từ provider gốc: instance Scoped đó thực chất gắn với scope gốc nên sống như singleton. `HttpCurrentUser` đọc claim trong constructor (chụp `sub` và `tenant` một lần từ `IHttpContextAccessor`), nên danh tính của request đầu tiên sau khi singleton được tạo bị đóng băng. Mọi request sau gọi `CanAsync` với danh tính đó: sai quyền, sai tenant. Test đơn vị không bắt được vì tự `new PermissionService(fakeUser)`, còn test tích hợp chạy dưới môi trường tên 'Test' nên ValidateScopes cũng tắt."),
			("4. Phương án A/B/C và trade-off", "A: đưa PermissionService về Scoped. Nhanh, an toàn, nhưng cache trong instance bị mất mỗi request; phải chuyển cache sang `IMemoryCache` (singleton) khoá theo tenant và user. B: giữ Singleton nhưng loại `ICurrentUser` khỏi service, truyền danh tính làm tham số `CanAsync(UserId, TenantId, ...)`, tức là service stateless. Giữ được hiệu năng và rõ ràng, nhưng phải sửa mọi chỗ gọi. C: tính quyền ngay trong token (claims) và dùng authorization handler. Hợp khi quyền ít đổi, nhưng token phình và khó thu hồi quyền tức thời. Mọi phương án đều phải xử lý sự cố bảo mật: xác định phạm vi bị lộ và thông báo."),
			("5. Cách làm được chọn và vì sao", "Hotfix ngay bằng A (ít rủi ro nhất: một dòng đăng ký) kèm cache quyền ở `IMemoryCache` khoá `tenant:user`, để chặn rò rỉ trong vài phút. Sau đó refactor sang B để lấy lại hiệu năng. Thêm ba lớp phòng thủ: (1) bật `ValidateScopes` và `ValidateOnBuild` ở mọi môi trường trừ khi có lý do cụ thể, và ít nhất ở CI; (2) một test khởi động dựng `WebApplicationFactory` rồi resolve mọi service gốc; (3) `HttpCurrentUser` ném lỗi nếu `HttpContext` null thay vì trả giá trị mặc định, và đọc claim lười (mỗi lần gọi) thay vì ở constructor. Phương án C chưa chọn vì nhu cầu thu hồi quyền nhanh."),
			("6. Rollout, rollback và đo lại", "Triển khai hotfix qua canary một phần nhỏ pod, chạy kịch bản hai tenant song song làm smoke test tự động và so khớp `TenantId` cho từng response. Theo dõi tỉ lệ lỗi và độ trễ p95 của endpoint quyền; nếu cache mới làm tăng tải DB thì tăng TTL trong giới hạn chấp nhận. Rollback là trả image cũ, nhưng KHÔNG nên rollback về bản có lỗi captive, nên cờ cấu hình chỉ dùng cho nhánh cache. Về mặt sự cố: truy vết log theo `TenantId` lệch với token để biết những ai có thể đã thấy dữ liệu của ai, báo bộ phận bảo mật và pháp lý theo quy trình công ty. Tiêu chí hoàn tất: 0 lệch tenant trong smoke test liên tục và log kiểm toán sạch."),
			("7. Bài học và bẫy khi phỏng vấn", "Bẫy 1: nói 'DbContext trong singleton gây lỗi concurrency' mà không nêu được rằng captive dependency còn làm RÒ RỈ DANH TÍNH, nghiêm trọng hơn nhiều. Bẫy 2: 'ở Dev chạy được là ổn' trong khi ValidateScopes chỉ mặc định bật ở Development. Bẫy 3: sửa bằng cách bọc `lock` hoặc chuyển ICurrentUser sang Singleton, che triệu chứng và làm tình hình tệ hơn. Điểm cộng: gọi đúng tên cơ chế (resolve từ provider gốc thì Scoped sống như Singleton), nêu cách chứng minh bằng mã băm instance và gcdump, đề xuất lớp phòng thủ tự động (ValidateScopes ở CI, test khởi động, analyzer), và coi đây là sự cố bảo mật có quy trình xử lý."),
		],
		"diagram": " Request A (tenant 1)   Request B (tenant 2)\n      |                      |\n      v                      v\n PermissionService (SINGLETON)  <-- tạo ở request A\n   |-- ICurrentUser  (chụp claim tenant 1 trong ctor)\n   '-- cache quyền\n\n B gọi CanAsync() -> dùng tenant 1  => RÒ RỈ DỮ LIỆU\n\n Sửa: service stateless  CanAsync(userId, tenantId)\n      hoặc Scoped + IMemoryCache khoá theo tenant:user",
		"code": r"""// Sửa B: service Singleton stateless, danh tính là tham số
builder.Services.AddSingleton<IPermissionService, PermissionService>();

public sealed class PermissionService(IMemoryCache cache, IDbContextFactory<AppDb> dbf)
    : IPermissionService
{
    public async Task<bool> CanAsync(string tenantId, string userId, string perm, CancellationToken ct)
    {
        var set = await cache.GetOrCreateAsync($"perm:{tenantId}:{userId}", async e =>
        {
            e.AbsoluteExpirationRelativeToNow = TimeSpan.FromMinutes(5);
            await using var db = await dbf.CreateDbContextAsync(ct);
            return await db.Grants.AsNoTracking()
                .Where(g => g.TenantId == tenantId && g.UserId == userId)
                .Select(g => g.Permission).ToHashSetAsync(ct);
        });
        return set!.Contains(perm);
    }
}

// Phòng thủ: bật kiểm tra ở mọi môi trường
builder.Host.UseDefaultServiceProvider(o =>
{
    o.ValidateScopes = true;
    o.ValidateOnBuild = true;
});
""",
		"qa_q": "Interviewer: Nếu `HttpCurrentUser` đọc claim lười từ IHttpContextAccessor mỗi lần gọi thì Singleton giữ nó có còn rò rỉ không? Bạn có chấp nhận thiết kế đó không?",
		"qa_a": "Khi đọc lười qua IHttpContextAccessor (dùng AsyncLocal), kết quả theo ngữ cảnh luồng hiện tại nên có thể không rò rỉ danh tính. Tôi vẫn không chấp nhận vì còn ba vấn đề: phụ thuộc ngầm vào việc luôn có HttpContext (gọi từ worker hay từ luồng nền sẽ null), hành vi khó kiểm thử vì danh tính ẩn sau trạng thái môi trường, và ValidateScopes vẫn từ chối đăng ký đó. Tôi ưu tiên service stateless nhận danh tính tường minh qua tham số; còn nếu cần danh tính ngầm thì giữ service Scoped để vòng đời khớp với request.",
	},
	{
		"id": "cs_x_middleware_order_leak",
		"topic": T_PIPE,
		"level": "adv",
		"title": "Case Study: Refactor Program.cs làm lọt auth, gãy CORS và vô hiệu rate limiter",
		"sections": [
			("1. Bối cảnh và triệu chứng (số liệu minh hoạ)", "Một PR 'dọn dẹp Program.cs' tách pipeline thành các extension method `UseApiPipeline()` và gom endpoint admin vào `MapGroup(\"/admin\")`. Sau khi lên Staging, bốn dấu hiệu xuất hiện cùng lúc: (1) QA gọi `GET /admin/users` không có token và nhận 200 kèm dữ liệu; (2) frontend ở domain khác báo CORS error ở mọi request có header Authorization, mà tab Network thấy OPTIONS trả 401; (3) `[EnableRateLimiting(\"api\")]` không còn chặn dù bắn tải vượt ngưỡng; (4) khi tenant không tồn tại, response trả trang lỗi kèm stack trace. Bốn lỗi này tưởng rời nhau nhưng cùng một họ: thứ tự và cấu trúc pipeline."),
			("2. Chẩn đoán: đọc gì, làm gì", "Không đoán theo từng triệu chứng mà đọc cả diff Program.cs. Với (1): gọi curl không token vào từng route admin; liệt kê endpoint qua `EndpointDataSource` và in metadata `IAuthorizeData` của từng endpoint, thấy nhóm `/admin` không có metadata nào. Với (2): `curl -i -X OPTIONS -H \"Origin: https://app.example\" -H \"Access-Control-Request-Method: POST\"` để thấy status thật là 401 và không có header `Access-Control-Allow-Origin`. Với (3): đọc vị trí `UseRateLimiter()` so với `UseRouting()`. Với (4): xem `UseExceptionHandler` nằm sau hay trước middleware tenant. Chạy lại bằng một integration test tạm thời cho từng giả thuyết."),
			("3. Nguyên nhân gốc (cơ chế)", "(1) Khi gom endpoint vào `MapGroup`, dòng `.RequireAuthorization()` đã bị bỏ sót và hệ thống chưa có `FallbackPolicy`, nên endpoint không có metadata nào cũng được middleware Authorization cho qua. (2) `UseCors()` được gọi trong một extension có điều kiện, trong khi WebApplication tự chèn Authentication và Authorization ngay sau Routing, nên chúng chạy trước CORS: preflight bị 401 và thiếu header CORS. Tài liệu yêu cầu gọi UseCors thì phải gọi tường minh Authentication/Authorization sau nó. (3) `UseRateLimiter()` bị đặt trước `UseRouting()`, trong khi limiter theo endpoint cần biết endpoint. (4) Middleware tenant đứng trước `UseExceptionHandler`, nên lỗi của nó không được handler bao. Thêm một nguy cơ nữa: `UseStaticFiles()` đứng trước Authorization thì file tĩnh không được bảo vệ."),
			("4. Phương án A/B/C và trade-off", "A: chỉ sửa thứ tự và thêm lại `RequireAuthorization` cho nhóm admin. Nhanh nhưng lần refactor sau có thể mắc lại lỗi tương tự. B: A cộng chính sách an toàn mặc định `FallbackPolicy` yêu cầu người dùng đã xác thực; endpoint công khai phải khai báo `AllowAnonymous()` tường minh, kèm test tự động. Chi phí là phải rà lại các endpoint công khai (login, health, webhook). C: chuyển toàn bộ xác thực sang API gateway. Giảm rủi ro ở dịch vụ nhưng thêm điểm lỗi, và dịch vụ vẫn nên tự bảo vệ (defense in depth). Chọn B."),
			("5. Cách làm được chọn và vì sao", "Viết lại pipeline tường minh, không dựa vào phần tự chèn: ForwardedHeaders, ExceptionHandler, HttpsRedirection, StaticFiles (chỉ cho thư mục công khai), Routing, Cors, Authentication, Authorization, RateLimiter, rồi endpoint. Đặt `FallbackPolicy` yêu cầu xác thực; health và login khai `AllowAnonymous()`; nhóm admin thêm `RequireAuthorization(\"Admin\")`. Thêm hai loại test: (1) liệt kê mọi endpoint từ `EndpointDataSource` và khẳng định mỗi endpoint hoặc có metadata authorize hoặc nằm trong danh sách cho phép ẩn danh được duyệt; (2) test OPTIONS preflight mong đợi 204 kèm header CORS, và test gọi không token mong đợi 401. Vì sao chọn B: lỗi 'quên một dòng' biến thành lỗi an toàn (từ chối) thay vì lỗi mở (cho qua)."),
			("6. Rollout, rollback và đo lại", "Chạy bộ test mới ở CI trước khi merge. Triển khai Staging, chạy smoke test: không token vào mọi route admin phải 401, preflight phải có header, vượt ngưỡng limiter phải 429, lỗi tenant phải ra ProblemDetails không có stack trace. Lên Production theo canary và theo dõi tỉ lệ 401/403 theo route, tỉ lệ preflight thành công, số request bị limiter chặn. Nếu FallbackPolicy chặn nhầm một endpoint công khai hợp lệ thì thêm `AllowAnonymous()` cho đúng endpoint đó, không nới policy chung. Rollback là trả image cũ nhưng nhớ rằng image cũ có thể mang lỗ hổng; chỉ dùng khi có biện pháp bù như chặn ở ingress."),
			("7. Bài học và bẫy khi phỏng vấn", "Bẫy 1: chỉ sửa từng triệu chứng mà không nhìn ra họ lỗi chung là thứ tự và cấu trúc pipeline. Bẫy 2: tin rằng 'không gọi UseAuthorization thì không có xác thực' trong khi WebApplication tự chèn khi đã AddAuthorization. Bẫy 3: bật AllowAnyOrigin để 'sửa CORS' trong khi gốc là preflight bị chặn trước CORS. Bẫy 4: quên rằng nhánh `app.Map`/`UseWhen` có pipeline riêng. Điểm cộng: nêu secure-by-default (FallbackPolicy), test liệt kê endpoint, test preflight, và quy tắc viết pipeline tường minh, ít ma thuật."),
		],
		"diagram": " Trước (lỗi):\n  Tenant -> ExceptionHandler -> StaticFiles -> RateLimiter\n  -> Routing -> Authn -> Authz -> Cors(muộn) -> /admin (không authz)\n\n Sau (đúng):\n  Forwarded -> ExceptionHandler -> Https -> Static(công khai)\n  -> Routing -> Cors -> Authn -> Authz -> RateLimiter\n  -> Tenant -> Endpoint\n  FallbackPolicy: mặc định phải đăng nhập",
		"code": r"""builder.Services.AddAuthorizationBuilder()
    .SetFallbackPolicy(new AuthorizationPolicyBuilder()
        .RequireAuthenticatedUser().Build());

var app = builder.Build();
app.UseForwardedHeaders();
app.UseExceptionHandler();
app.UseHttpsRedirection();
app.UseStaticFiles();                 // chỉ chứa tài nguyên công khai
app.UseRouting();
app.UseCors();
app.UseAuthentication();
app.UseAuthorization();
app.UseRateLimiter();                 // sau Routing vì dùng theo endpoint
app.UseMiddleware<TenantMiddleware>(); // nằm sau ExceptionHandler

app.MapGet("/health/live", () => Results.Ok()).AllowAnonymous();
app.MapGroup("/admin").RequireAuthorization("Admin").MapAdminEndpoints();

// test: mọi endpoint phải có authorize metadata hoặc nằm trong allow-list
var eds = app.Services.GetRequiredService<EndpointDataSource>();
foreach (var ep in eds.Endpoints)
    Assert.True(ep.Metadata.GetMetadata<IAuthorizeData>() is not null
             || ep.Metadata.GetMetadata<IAllowAnonymous>() is not null, ep.DisplayName);
""",
		"qa_q": "Interviewer: Đặt FallbackPolicy yêu cầu đăng nhập có đủ để bảo vệ file tĩnh và endpoint health không? Bạn xử lý ngoại lệ thế nào?",
		"qa_a": "Không đủ hoàn toàn. FallbackPolicy chỉ áp cho request đi qua middleware Authorization; file tĩnh được UseStaticFiles phục vụ TRƯỚC middleware đó thì không được bảo vệ, nên thư mục tĩnh chỉ được chứa tài nguyên công khai, còn tài nguyên riêng phải đi qua endpoint có xác thực. Với health, login, webhook tôi khai AllowAnonymous tường minh theo từng endpoint và đưa vào danh sách cho phép trong test để mọi ngoại lệ đều qua review. Webhook nên có xác thực riêng (chữ ký HMAC) thay vì để mở hoàn toàn.",
	},
]

LABS = [
	{
		"id": "lb_net_singleton_dbfactory",
		"topic": T_DI,
		"level": "mid",
		"title": "Singleton cache dùng IDbContextFactory",
		"task": "`PriceCache` là Singleton nhưng đang inject `AppDb db` (Scoped): captive dependency. Viết lại: inject `IDbContextFactory<AppDb> factory`; trong `ReloadAsync(CancellationToken ct)` mở `await using var db = await factory.CreateDbContextAsync(ct)`, rồi nạp `_prices` bằng `db.Products.AsNoTracking().ToDictionaryAsync(p => p.Id, p => p.Price, ct)`.",
		"starter": "public sealed class PriceCache(AppDb db)\n{\n\tprivate Dictionary<long, decimal> _prices = new();\n\n\tpublic async Task ReloadAsync(CancellationToken ct) =>\n\t\t_prices = await db.Products.ToDictionaryAsync(p => p.Id, p => p.Price, ct);\n}\n",
		"hints": [
			"Constructor mới: `public sealed class PriceCache(IDbContextFactory<AppDb> factory)`.",
			"Thân hàm: `await using var db = await factory.CreateDbContextAsync(ct);` rồi mới `db.Products.AsNoTracking()...`.",
		],
		"solution": "public sealed class PriceCache(IDbContextFactory<AppDb> factory)\n{\n\tprivate Dictionary<long, decimal> _prices = new();\n\n\tpublic async Task ReloadAsync(CancellationToken ct)\n\t{\n\t\tawait using var db = await factory.CreateDbContextAsync(ct);\n\t\t_prices = await db.Products.AsNoTracking().ToDictionaryAsync(p => p.Id, p => p.Price, ct);\n\t}\n}\n",
		"explain": "Singleton sống suốt process nên không được giữ DbContext Scoped (không thread-safe, tracker phình, dữ liệu cũ). Factory tạo DbContext ngắn hạn cho từng lần nạp và người gọi sở hữu nó nên phải `await using`. `AsNoTracking` vì dữ liệu chỉ đọc. Khác với IServiceScopeFactory: factory gọn hơn khi chỉ cần DbContext, scope dùng khi cần nhiều service Scoped.",
		"checks": {
			"must": [
				[r"IDbContextFactory\s*<\s*AppDb\s*>\s+\w+", "inject IDbContextFactory<AppDb>"],
				[r"CreateDbContext(Async)?\s*\(", "tạo DbContext bằng CreateDbContextAsync"],
				[r"(await\s+using|\busing)\s+(var|\w+)\s+\w+\s*=", "dispose DbContext bằng using/await using"],
				[r"AsNoTracking\s*\(", "AsNoTracking cho truy vấn chỉ đọc"],
				[r"ToDictionaryAsync\s*\(", "ToDictionaryAsync"],
			],
			"forbid": [
				[r"[(,]\s*AppDb\s+\w+", "không inject AppDb Scoped vào Singleton"],
				[r"\.Result\b|\.\s*Wait\s*\(|GetAwaiter\s*\(\s*\)\s*\.\s*GetResult", "không chặn đồng bộ"],
			],
		},
	},
	{
		"id": "lb_net_scope_per_iteration",
		"topic": T_DI,
		"level": "mid",
		"title": "Worker: tạo scope MỖI vòng lặp",
		"task": "`Sweeper : BackgroundService` đã dùng `IServiceScopeFactory scopes` nhưng tạo scope một lần ngoài vòng lặp nên DbContext sống mãi và tracker phình. Viết lại `ExecuteAsync(CancellationToken ct)`: `while (!ct.IsCancellationRequested)`; trong thân vòng lặp `await using var scope = scopes.CreateAsyncScope()`, lấy `AppDb` bằng `GetRequiredService`, xoá session quá hạn bằng `ExecuteDeleteAsync(ct)`, rồi `await Task.Delay(TimeSpan.FromMinutes(1), ct)`.",
		"starter": "protected override async Task ExecuteAsync(CancellationToken ct)\n{\n\tawait using var scope = scopes.CreateAsyncScope();\n\tvar db = scope.ServiceProvider.GetRequiredService<AppDb>();\n\twhile (!ct.IsCancellationRequested)\n\t{\n\t\tawait db.Sessions.Where(s => s.ExpiresAt < DateTime.UtcNow).ExecuteDeleteAsync(ct);\n\t\tawait Task.Delay(TimeSpan.FromMinutes(1), ct);\n\t}\n}\n",
		"hints": [
			"Dời hai dòng tạo scope và lấy AppDb vào TRONG khối `while`.",
			"`await using var scope = scopes.CreateAsyncScope();` ngay dòng đầu của thân vòng lặp; scope tự dispose khi hết vòng.",
		],
		"solution": "protected override async Task ExecuteAsync(CancellationToken ct)\n{\n\twhile (!ct.IsCancellationRequested)\n\t{\n\t\tawait using var scope = scopes.CreateAsyncScope();\n\t\tvar db = scope.ServiceProvider.GetRequiredService<AppDb>();\n\t\tawait db.Sessions.Where(s => s.ExpiresAt < DateTime.UtcNow).ExecuteDeleteAsync(ct);\n\t\tawait Task.Delay(TimeSpan.FromMinutes(1), ct);\n\t}\n}\n",
		"explain": "Scope quyết định vòng đời của DbContext. Tạo scope ngoài vòng lặp biến DbContext thành singleton thực tế: ChangeTracker giữ entity cũ, dữ liệu lỗi thời, và kết nối giữ mãi. Mỗi vòng một scope nghĩa là mỗi đơn vị công việc có DbContext riêng và được dispose đúng lúc. `Task.Delay` có token để thoát nhanh khi host dừng.",
		"checks": {
			"must": [
				[r"while\s*\(\s*!\s*\w+\s*\.\s*IsCancellationRequested\s*\)", "vòng lặp theo token huỷ"],
				[r"while\s*\([^)]*\)\s*\{[\s\S]*?Create(Async)?Scope\s*\(", "tạo scope BÊN TRONG vòng lặp"],
				[r"GetRequiredService\s*<\s*AppDb\s*>", "lấy AppDb từ scope"],
				[r"ExecuteDeleteAsync\s*\(", "ExecuteDeleteAsync"],
				[r"Task\s*\.\s*Delay\s*\([^;]*,\s*\w+\s*\)", "Task.Delay có token"],
			],
			"forbid": [
				[r"Create(Async)?Scope\s*\([^;]*;[\s\S]*while\s*\(", "không tạo scope trước vòng lặp"],
				[r"Thread\s*\.\s*Sleep", "bỏ Thread.Sleep"],
				[r"while\s*\(\s*true\s*\)", "bỏ while (true)"],
			],
		},
	},
	{
		"id": "lb_net_pipeline_order",
		"topic": T_PIPE,
		"level": "mid",
		"title": "Sắp lại thứ tự middleware",
		"task": "Chuỗi middleware dưới đây sai hết: auth đảo ngược, exception handler ở cuối, rate limiter (dùng theo endpoint) đứng trước routing. Viết lại thứ tự đúng: `UseExceptionHandler`, `UseRouting`, `UseCors`, `UseAuthentication`, `UseAuthorization`, `UseRateLimiter`, rồi `MapControllers`.",
		"starter": "app.UseAuthorization();\napp.UseAuthentication();\napp.UseRateLimiter();\napp.UseRouting();\napp.UseCors();\napp.UseExceptionHandler();\napp.MapControllers();\n",
		"hints": [
			"ExceptionHandler phải bao tất cả nên đứng đầu; Routing chọn endpoint trước các middleware cần biết endpoint.",
			"Thứ tự: ExceptionHandler, Routing, Cors, Authentication, Authorization, RateLimiter, MapControllers.",
		],
		"solution": "app.UseExceptionHandler();\napp.UseRouting();\napp.UseCors();\napp.UseAuthentication();\napp.UseAuthorization();\napp.UseRateLimiter();\napp.MapControllers();\n",
		"explain": "Mỗi middleware chỉ bao được thứ chạy sau nó. ExceptionHandler đứng đầu để bắt lỗi của tất cả; Routing xác định endpoint trước khi Authorization đọc metadata và RateLimiter đọc policy theo endpoint; CORS đứng trước auth để preflight không bị 401; Authentication dựng danh tính trước khi Authorization kiểm quyền.",
		"checks": {
			"must": [
				[r"UseExceptionHandler\s*\([^)]*\)[\s\S]*UseRouting\s*\(", "UseExceptionHandler đứng trước UseRouting"],
				[r"UseRouting\s*\(\s*\)[\s\S]*UseCors\s*\(", "UseCors sau UseRouting"],
				[r"UseCors\s*\([^)]*\)[\s\S]*UseAuthentication\s*\(", "UseCors trước UseAuthentication"],
				[r"UseAuthentication\s*\(\s*\)[\s\S]*UseAuthorization\s*\(", "UseAuthentication trước UseAuthorization"],
				[r"UseRouting\s*\(\s*\)[\s\S]*UseRateLimiter\s*\(", "UseRateLimiter sau UseRouting"],
				[r"UseRateLimiter\s*\(\s*\)[\s\S]*MapControllers\s*\(", "MapControllers ở cuối"],
			],
			"forbid": [
				[r"UseAuthorization\s*\(\s*\)[\s\S]*UseAuthentication\s*\(", "không đặt Authorization trước Authentication"],
				[r"UseAuthorization\s*\(\s*\)[\s\S]*UseCors\s*\(", "không đặt CORS sau Authorization"],
				[r"UseRateLimiter\s*\(\s*\)[\s\S]*UseRouting\s*\(", "không đặt RateLimiter trước Routing"],
				[r"UseRouting\s*\(\s*\)[\s\S]*UseExceptionHandler\s*\(", "không đặt ExceptionHandler sau Routing"],
			],
		},
	},
	{
		"id": "lb_net_options_validate_start",
		"topic": T_PIPE,
		"level": "mid",
		"title": "Options có validation và ValidateOnStart",
		"task": "`Jwt` đang đăng ký bằng `Configure<JwtOptions>` nên thiếu khoá thì app vẫn chạy với `Key = \"\"`. Thêm `[Required, MinLength(32)]` lên `Key`, rồi đăng ký bằng `AddOptions<JwtOptions>()` + `BindConfiguration(\"Jwt\")` + `ValidateDataAnnotations()` + `ValidateOnStart()`. Không dùng `Configure<JwtOptions>`.",
		"starter": "public sealed class JwtOptions\n{\n\tpublic string Key { get; set; } = \"\";\n}\n\nbuilder.Services.Configure<JwtOptions>(builder.Configuration.GetSection(\"Jwt\"));\n",
		"hints": [
			"Lớp options cần attribute: `[Required, MinLength(32)] public string Key { get; set; } = \"\";`",
			"`builder.Services.AddOptions<JwtOptions>().BindConfiguration(\"Jwt\").ValidateDataAnnotations().ValidateOnStart();`",
		],
		"solution": "public sealed class JwtOptions\n{\n\t[Required, MinLength(32)] public string Key { get; set; } = \"\";\n}\n\nbuilder.Services.AddOptions<JwtOptions>()\n\t.BindConfiguration(\"Jwt\")\n\t.ValidateDataAnnotations()\n\t.ValidateOnStart();\n",
		"explain": "`Configure<T>` chỉ bind, không kiểm tra gì nên config thiếu chỉ lộ khi có người dùng giá trị rỗng. `ValidateDataAnnotations()` chạy các attribute; `ValidateOnStart()` kéo việc validate lên lúc host khởi động, nên pod sai cấu hình không bao giờ nhận traffic. `[Required]` một mình không bắt được chuỗi rỗng ngắn, nên thêm `MinLength`.",
		"checks": {
			"must": [
				[r"AddOptions\s*<\s*JwtOptions\s*>\s*\(\s*\)", "AddOptions<JwtOptions>()"],
				[r"(BindConfiguration\s*\(\s*\"Jwt\"|\.\s*Bind\s*\([^;]*GetSection\s*\(\s*\"Jwt\")", "bind section Jwt"],
				[r"ValidateDataAnnotations\s*\(\s*\)", "ValidateDataAnnotations()"],
				[r"ValidateOnStart\s*\(\s*\)", "ValidateOnStart()"],
				[r"\[\s*(Required|MinLength|StringLength)", "attribute validation trên lớp options"],
			],
			"forbid": [
				[r"\.\s*Configure\s*<\s*JwtOptions", "không dùng Configure<JwtOptions> (không validate)"],
			],
		},
	},
	{
		"id": "lb_net_middleware_apikey_scoped",
		"topic": T_PIPE,
		"level": "mid",
		"title": "Middleware API key: async, Scoped qua InvokeAsync, short-circuit",
		"task": "`ApiKeyMiddleware` đang nhận `IApiKeyStore` (Scoped) ở constructor, gọi `.Result`, và vẫn chạy tiếp pipeline khi key sai. Viết lại: `InvokeAsync(HttpContext ctx, IApiKeyStore store)`, `await store.IsValidAsync(key, ctx.RequestAborted)`; key sai thì gán 401 rồi `return` (không gọi `next`); ngược lại `await next(ctx)`.",
		"starter": "public sealed class ApiKeyMiddleware(RequestDelegate next, IApiKeyStore store)\n{\n\tpublic async Task InvokeAsync(HttpContext ctx)\n\t{\n\t\tvar key = ctx.Request.Headers[\"X-Api-Key\"].ToString();\n\t\tif (!store.IsValidAsync(key).Result) ctx.Response.StatusCode = 401;\n\t\tawait next(ctx);\n\t}\n}\n",
		"hints": [
			"Middleware convention là singleton nên service Scoped phải vào tham số của `InvokeAsync`, constructor chỉ giữ `RequestDelegate next`.",
			"`if (!await store.IsValidAsync(key, ctx.RequestAborted)) { ctx.Response.StatusCode = 401; return; }` rồi `await next(ctx);`",
		],
		"solution": "public sealed class ApiKeyMiddleware(RequestDelegate next)\n{\n\tpublic async Task InvokeAsync(HttpContext ctx, IApiKeyStore store)\n\t{\n\t\tvar key = ctx.Request.Headers[\"X-Api-Key\"].ToString();\n\t\tif (!await store.IsValidAsync(key, ctx.RequestAborted))\n\t\t{\n\t\t\tctx.Response.StatusCode = StatusCodes.Status401Unauthorized;\n\t\t\treturn;\n\t\t}\n\t\tawait next(ctx);\n\t}\n}\n",
		"explain": "Middleware theo convention được dựng một lần lúc khởi động (vòng đời ứng dụng), nên service Scoped nhận ở constructor thành captive dependency; nhận ở `InvokeAsync` thì mỗi request có instance đúng scope. `.Result` chặn thread ThreadPool; `await` cùng `RequestAborted` cho phép dừng khi client huỷ. Short-circuit là trả response mà không gọi `next`, nếu quên `return` thì request vẫn chạy tiếp tới endpoint dù đã bị từ chối.",
		"checks": {
			"must": [
				[r"InvokeAsync\s*\(\s*HttpContext\s+\w+\s*,\s*IApiKeyStore\s+\w+\s*\)", "InvokeAsync(HttpContext ctx, IApiKeyStore store)"],
				[r"await\s+\w+\s*\.\s*IsValidAsync\s*\(", "await IsValidAsync"],
				[r"RequestAborted", "truyền ctx.RequestAborted"],
				[r"(401|Status401Unauthorized)[\s\S]*?(\breturn\s*;|\belse\b)|\belse\b[\s\S]*?(401|Status401Unauthorized)", "trả 401 rồi short-circuit (không chạy tiếp)"],
				[r"await\s+_?next\s*\(", "await next(ctx) khi key hợp lệ"],
			],
			"forbid": [
				[r"\(\s*RequestDelegate\s+\w+\s*,\s*IApiKeyStore", "không nhận IApiKeyStore (Scoped) ở constructor"],
				[r"\.Result\b|\.\s*Wait\s*\(|GetAwaiter\s*\(\s*\)\s*\.\s*GetResult", "không chặn đồng bộ"],
			],
		},
	},
	{
		"id": "lb_net_options_monitor_singleton",
		"topic": T_PIPE,
		"level": "mid",
		"title": "Singleton đọc config reload nóng bằng IOptionsMonitor",
		"task": "`FeatureGate` là Singleton, chụp `opt.Value.NewCheckout` vào field lúc khởi tạo nên đổi ConfigMap không có tác dụng. Viết lại: inject `IOptionsMonitor<FeatureOptions> opt` và để `IsOn()` trả `opt.CurrentValue.NewCheckout` ở MỖI lần gọi; không lưu giá trị vào field.",
		"starter": "public sealed class FeatureGate(IOptions<FeatureOptions> opt)\n{\n\tprivate readonly bool _on = opt.Value.NewCheckout;\n\n\tpublic bool IsOn() => _on;\n}\n",
		"hints": [
			"Đổi kiểu tham số constructor sang `IOptionsMonitor<FeatureOptions>`.",
			"`public bool IsOn() => opt.CurrentValue.NewCheckout;` và bỏ field `_on`.",
		],
		"solution": "public sealed class FeatureGate(IOptionsMonitor<FeatureOptions> opt)\n{\n\tpublic bool IsOn() => opt.CurrentValue.NewCheckout;\n}\n",
		"explain": "`IOptions<T>` đọc một lần và không đổi, còn việc chụp giá trị vào field đóng băng nó luôn. `IOptionsMonitor<T>` là singleton có `CurrentValue` luôn là giá trị mới nhất và dùng được ở mọi lifetime. `IOptionsSnapshot<T>` là Scoped nên không dùng cho Singleton. Lưu ý biến môi trường không reload khi tiến trình chạy; cần nguồn hỗ trợ reload như file mount.",
		"checks": {
			"must": [
				[r"IOptionsMonitor\s*<\s*FeatureOptions\s*>\s+\w+", "inject IOptionsMonitor<FeatureOptions>"],
				[r"\.\s*CurrentValue\b", "đọc .CurrentValue"],
				[r"IsOn\s*\(\s*\)\s*(=>|\{)[^;]*CurrentValue", "đọc CurrentValue ngay trong IsOn()"],
			],
			"forbid": [
				[r"IOptions\s*<", "không dùng IOptions<T> (không reload)"],
				[r"IOptionsSnapshot\s*<", "không dùng IOptionsSnapshot<T> (Scoped) trong Singleton"],
				[r"\bprivate\s+(readonly\s+)?bool\b", "không chụp giá trị vào field"],
			],
		},
	},
	{
		"id": "lb_net_ch_http_idempotency",
		"topic": "Locking, Oversell & Idempotency",
		"level": "adv",
		"title": "Chaos: POST /payments với Idempotency-Key, retry và crash",
		"task": "Mô phỏng `POST /payments` bằng `handle(msg, db)` với msg {id, key, amount}: `key` là Idempotency-Key, `id` là mã request. Key mới: trừ `amount` khỏi `balance`, lưu `idem:<key>` và ghi `resp:<id>` = 201. Cùng key cùng amount (client retry): không trừ nữa, `resp:<id>` = 201. Cùng key nhưng amount khác: không trừ, `resp:<id>` = 409. Client retry khi timeout và process có thể chết giữa chừng.",
		"starter": "def handle(msg, db):\n    if db.get('idem:' + msg['key']) is None:\n        db.add('balance', -msg['amount'])\n        db.put('idem:' + msg['key'], msg['amount'])\n    db.put('resp:' + msg['id'], 201)\n",
		"hints": [
			"Lưu amount gốc cùng key để so sánh: key đã có mà amount khác thì trả 409 chứ không phải 201.",
			"Đọc `idem:<key>`, trừ tiền, ghi `idem:` và `resp:` đều phải nằm trong một `with db.tx():` để crash không để lại trạng thái nửa vời.",
		],
		"solution": "def handle(msg, db):\n    with db.tx():\n        saved = db.get('idem:' + msg['key'])\n        if saved is None:\n            db.put('idem:' + msg['key'], {'amount': msg['amount']})\n            db.add('balance', -msg['amount'])\n            db.put('resp:' + msg['id'], 201)\n        elif saved['amount'] == msg['amount']:\n            db.put('resp:' + msg['id'], 201)\n        else:\n            db.put('resp:' + msg['id'], 409)\n",
		"explain": "Idempotency-Key cần hai thứ: (1) bản ghi key và hiệu ứng cùng một transaction (hoặc unique index làm cổng nguyên tử), nếu không crash ở giữa sẽ trừ tiền mà không lưu key hoặc ngược lại; (2) so sánh nội dung (ở đây amount, thực tế là hash body) để cùng key khác nội dung bị từ chối 409 thay vì trả nhầm kết quả cũ. Client retry giống hệt thì trả lại kết quả đã lưu.",
		"chaos": {
			"entry": "handle",
			"db": {"balance": 100},
			"messages": [{"id": "r1", "key": "k1", "amount": 30}, {"id": "r2", "key": "k1", "amount": 99}, {"id": "r3", "key": "k2", "amount": 20}],
			"expect": {"balance": 50, "resp:r1": 201, "resp:r2": 409, "resp:r3": 201},
		},
	},
	{
		"id": "lb_net_ch_inbox_consumer",
		"topic": T_DIST,
		"level": "adv",
		"title": "Chaos: consumer kiểu MassTransit + Inbox, 1 lần dù giao trùng và crash",
		"task": "Mô phỏng `Consume(ConsumeContext<PaymentCaptured>)` bằng `handle(msg, db)` với msg {id, order, amount}. Mỗi message phải: đặt `order:<order>` thành 'Paid' và cộng `amount` vào `revenue`, đúng một lần dù broker giao trùng hoặc process chết giữa chừng rồi giao lại. Dùng bản ghi Inbox `inbox:<id>`. Bản mẫu qua được giao trùng nhưng trượt kịch bản crash.",
		"starter": "def handle(msg, db):\n    if db.get('inbox:' + msg['id']):\n        return\n    db.put('order:' + msg['order'], 'Paid')\n    db.add('revenue', msg['amount'])\n    db.put('inbox:' + msg['id'], True)\n",
		"hints": [
			"Nếu crash sau `db.add('revenue', ...)` nhưng trước khi ghi inbox, lần giao lại sẽ cộng doanh thu thêm lần nữa.",
			"Gói cả ghi inbox lẫn hiệu ứng vào một `with db.tx():` và dùng `db.put_if_absent('inbox:' + msg['id'], True)` làm điều kiện.",
		],
		"solution": "def handle(msg, db):\n    with db.tx():\n        if db.put_if_absent('inbox:' + msg['id'], True):\n            db.put('order:' + msg['order'], 'Paid')\n            db.add('revenue', msg['amount'])\n",
		"explain": "Kiểm tra rồi ghi dấu ở cuối là check-then-act không nguyên tử: crash giữa hiệu ứng và dấu làm hiệu ứng chạy hai lần. Inbox đúng cách là ghi dấu và hiệu ứng trong CÙNG một transaction (như `ProcessedMessages` cùng `SaveChanges` trong consumer EF/MassTransit): hoặc cả hai cùng commit, hoặc cả hai cùng huỷ. Hiệu ứng ngoài DB (gửi email, gọi HTTP) vẫn cần idempotency key riêng.",
		"chaos": {
			"entry": "handle",
			"db": {"revenue": 0},
			"messages": [{"id": "m1", "order": "o1", "amount": 50}, {"id": "m2", "order": "o2", "amount": 70}],
			"expect": {"revenue": 120, "order:o1": "Paid", "order:o2": "Paid"},
		},
	},
]
