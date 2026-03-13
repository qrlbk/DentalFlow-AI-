import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export default function AdminPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold">Суперадмин</h1>
      <Card>
        <CardHeader>
          <CardTitle>Администрирование платформы</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-muted-foreground">Тенанты, состояние, флаги. Требуется роль суперадмина.</p>
        </CardContent>
      </Card>
    </div>
  );
}
