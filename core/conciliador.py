import pandas as pd


class Conciliador:

    def __init__(self, diot_df, iva_df, ieps_df, df_227):

        self.diot_df = diot_df.copy()
        self.iva_df = iva_df
        self.ieps_df = ieps_df
        self.df_227 = df_227

    def agrupar_contabilidad(self, df, nombre):

        grouped = df.groupby("CEGAP", as_index=False).agg(
            {
                "IMPORTE": "sum",
                "POLIZA": lambda x: ", ".join(x.astype(str).unique()[:10]),
                "FECHA": lambda x: ", ".join(x.astype(str).unique()[:10]),
            }
        )

        grouped = grouped.rename(
            columns={
                "IMPORTE": f"IMPORTE_{nombre}",
                "POLIZA": f"POLIZA_{nombre}",
                "FECHA": f"FECHA_{nombre}",
            }
        )

        return grouped

    # =========================
    # AGRUPAR INFORMACION DIOT
    # =========================

    def agrupar_diot(self):

        grouped = self.diot_df.groupby("CEGAP", as_index=False).agg(
            {
                self.diot_df.columns[7]: lambda x: ", ".join(
                    x.dropna().astype(str).unique()[:10]
                ),
                self.diot_df.columns[109]: lambda x: ", ".join(
                    x.dropna().astype(str).unique()[:10]
                ),
                self.diot_df.columns[11]: lambda x: ", ".join(
                    x.dropna().astype(str).unique()[:10]
                ),
                self.diot_df.columns[0]: lambda x: ", ".join(
                    x.dropna().astype(str).unique()[:10]
                ),
            }
        )

        grouped = grouped.rename(
            columns={
                self.diot_df.columns[7]: "POLIZA_DIOT",
                self.diot_df.columns[109]: "FECHA_DIOT",
                self.diot_df.columns[11]: "FORMA_PAGO_DIOT",
                self.diot_df.columns[0]: "ESTADO_DIOT",
            }
        )

        return grouped

    def generar_estado(self, row, tipo):

        diot = round(row[f"DIOT_{tipo}"], 2)

        importe = round(row[f"IMPORTE_{tipo}"], 2)

        poliza = row.get(f"POLIZA_{tipo}", "")
        fecha = row.get(f"FECHA_{tipo}", "")

        poliza_diot = row.get("POLIZA_DIOT", "")
        fecha_diot = row.get("FECHA_DIOT", "")
        forma_pago_diot = row.get("FORMA_PAGO_DIOT", "")
        estado_diot = row.get("ESTADO_DIOT", "")

        if pd.isna(poliza):
            poliza = ""

        if pd.isna(fecha):
            fecha = ""

        # OK
        if diot == importe:
            return "OK"

        # Existe en DIOT pero no en contabilidad
        if diot != 0 and importe == 0:

            return (
                f"No registrado en contabilidad | "
                f"Poliza DIOT: {poliza_diot} | "
                f"Fecha DIOT: {fecha_diot} | "
                f"Forma de pago: {forma_pago_diot} | "
                f"Estado: {estado_diot}"
            )

        # Existe en contabilidad pero no en DIOT
        if diot == 0 and importe != 0:

            return (
                f"No registrado en DIOT | "
                f"Poliza(s): {poliza} | "
                f"Fecha(s): {fecha}"
            )

        # Diferencia normal
        return f"Diferencia {tipo} | " f"Poliza(s): {poliza} | " f"Fecha(s): {fecha}"

    def conciliar(self):

        print("Agrupando DIOT...")

        diot_grouped = self.agrupar_diot()

        print("Agrupando IVA...")

        iva_grouped = self.agrupar_contabilidad(self.iva_df, "IVA")

        print("Agrupando IEPS...")

        ieps_grouped = self.agrupar_contabilidad(self.ieps_df, "IEPS")

        print("Agrupando 227...")

        df_227_grouped = self.agrupar_contabilidad(self.df_227, "227")

        print("Realizando merges...")

        result = self.diot_df.copy()

        # Incorporar información agrupada de DIOT
        result = pd.merge(result, diot_grouped, on="CEGAP", how="outer")

        result = pd.merge(result, iva_grouped, on="CEGAP", how="outer")

        result = pd.merge(result, ieps_grouped, on="CEGAP", how="outer")

        result = pd.merge(result, df_227_grouped, on="CEGAP", how="outer")

        tipos = ["IVA", "IEPS", "227"]

        # =========================
        # VALIDAR COLUMNAS
        # =========================

        for tipo in tipos:

            if f"IMPORTE_{tipo}" not in result.columns:
                result[f"IMPORTE_{tipo}"] = 0

            if f"POLIZA_{tipo}" not in result.columns:
                result[f"POLIZA_{tipo}"] = ""

            if f"FECHA_{tipo}" not in result.columns:
                result[f"FECHA_{tipo}"] = ""

        print("Calculando diferencias...")

        # =========================
        # DIFERENCIAS
        # =========================

        for tipo in tipos:

            result[f"DIOT_{tipo}"] = result[f"DIOT_{tipo}"].fillna(0).round(2)

            result[f"IMPORTE_{tipo}"] = result[f"IMPORTE_{tipo}"].fillna(0).round(2)

            result[f"DIFERENCIA_{tipo}"] = (
                result[f"DIOT_{tipo}"] - result[f"IMPORTE_{tipo}"]
            ).round(2)

        print("Generando estados...")

        # =========================
        # ESTADOS
        # =========================

        for tipo in tipos:

            result[f"ESTADO_{tipo}"] = result.apply(
                lambda row: self.generar_estado(row, tipo), axis=1
            )

        # =========================
        # ORDEN COLUMNAS
        # =========================

        result = result[
            [
                "CEGAP",
                "DIOT_IVA",
                "DIOT_IEPS",
                "DIOT_227",
                "POLIZA_IVA",
                "IMPORTE_IVA",
                "DIFERENCIA_IVA",
                "ESTADO_IVA",
                "POLIZA_IEPS",
                "IMPORTE_IEPS",
                "DIFERENCIA_IEPS",
                "ESTADO_IEPS",
                "POLIZA_227",
                "IMPORTE_227",
                "DIFERENCIA_227",
                "ESTADO_227",
            ]
        ]

        print("Generando fila TOTAL...")

        total_row = {
            "CEGAP": "TOTAL",
            "DIFERENCIA_IVA": result["DIFERENCIA_IVA"].sum(),
            "DIFERENCIA_IEPS": result["DIFERENCIA_IEPS"].sum(),
            "DIFERENCIA_227": result["DIFERENCIA_227"].sum(),
        }

        result = pd.concat([result, pd.DataFrame([total_row])], ignore_index=True)

        return result
